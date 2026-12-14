import importlib
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone

from services.matching_service import (
    calculate_education_score,
    calculate_match_scores,
    skills_match,
)


def _install_stub_modules():
    """Install lightweight stubs only when Flask/PyMongo/GenAI are absent in test env."""
    if 'dotenv' not in sys.modules:
        dotenv_mod = types.ModuleType('dotenv')
        dotenv_mod.load_dotenv = lambda *a, **kw: None
        sys.modules['dotenv'] = dotenv_mod

    if 'bson' not in sys.modules:
        bson_mod = types.ModuleType('bson')
        bson_mod.ObjectId = lambda v=None: str(v) if v is not None else 'objid'
        sys.modules['bson'] = bson_mod

    if 'pymongo' not in sys.modules:
        pymongo_mod = types.ModuleType('pymongo')

        class _DummyDB:
            def __getitem__(self, name):
                return self

        class _DummyClient:
            def __init__(self, *a, **kw):
                pass

            def get_default_database(self):
                return _DummyDB()

        pymongo_mod.MongoClient = _DummyClient
        sys.modules['pymongo'] = pymongo_mod

    if 'flask' not in sys.modules:
        flask_mod = types.ModuleType('flask')

        class _DummyBP:
            def __init__(self, *a, **kw):
                pass

            def route(self, *a, **kw):
                return lambda fn: fn

        flask_mod.Blueprint = _DummyBP
        flask_mod.request = types.SimpleNamespace(args={}, get_json=lambda **kw: {})
        flask_mod.jsonify = lambda obj: obj
        sys.modules['flask'] = flask_mod

    if 'flask_jwt_extended' not in sys.modules:
        jwt_mod = types.ModuleType('flask_jwt_extended')
        jwt_mod.jwt_required = lambda *a, **kw: (lambda fn: fn)
        jwt_mod.get_jwt_identity = lambda: '{}'
        sys.modules['flask_jwt_extended'] = jwt_mod

    if 'google' not in sys.modules:
        google_mod = types.ModuleType('google')
        genai_mod = types.ModuleType('google.generativeai')
        genai_mod.configure = lambda **kw: None
        genai_mod.GenerativeModel = lambda *a, **kw: None
        google_mod.generativeai = genai_mod
        sys.modules['google'] = google_mod
        sys.modules['google.generativeai'] = genai_mod


_install_stub_modules()
analytics_mod = importlib.import_module('routes.analytics')
ai_service_mod = importlib.import_module('services.ai_service')
applications_mod = importlib.import_module('routes.applications')


class TestMatchingService(unittest.TestCase):
    def test_no_false_substring_matches(self):
        self.assertFalse(skills_match('java', ['JavaScript', 'React']))
        self.assertFalse(skills_match('c', ['React', 'CSS']))
        self.assertTrue(skills_match('javascript', ['JS', 'Node.js']))
        self.assertTrue(skills_match('postgresql', ['Postgres', 'Python']))

    def test_education_scoring_is_not_hardcoded(self):
        high = calculate_education_score('Master', ['M.Tech Computer Science, IIIT'])
        low = calculate_education_score('Master', ['Diploma in IT'])
        missing = calculate_education_score('', [])
        self.assertEqual(high, 100.0)
        self.assertLess(low, 75.0)
        self.assertEqual(missing, 50.0)

    def test_overall_weighted_score(self):
        scores = calculate_match_scores(
            job_required_skills=['Python', 'MongoDB', 'React'],
            candidate_skills=['Python', 'Mongo'],
            job_min_experience=24,
            candidate_experience=12,
            job_required_education='B.Tech',
            candidate_education=['B.Tech ECE, IIIT Una'],
        )
        # skill: 2/3 = 66.67 * 0.6 = 40.0
        # exp: 12/24 = 50.0 * 0.3 = 15.0
        # edu: 100.0 * 0.1 = 10.0
        self.assertAlmostEqual(scores['skill_score'], 66.67, places=2)
        self.assertEqual(scores['experience_score'], 50.0)
        self.assertEqual(scores['education_score'], 100.0)
        self.assertAlmostEqual(scores['match_score'], 65.0, places=2)
        self.assertEqual(scores['missing_skills'], ['react'])


class TestOperationalAnalyticsAndSLA(unittest.TestCase):
    def test_funnel_sla_and_skill_gaps(self):
        now = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
        jobs = [
            {
                '_id': 'job1',
                'title': 'Backend Engineer',
                'client_name': 'Zepto',
                'status': 'OPEN',
                'target_sla_hours': 48,
            }
        ]
        candidates_by_id = {
            'c1': {'_id': 'c1', 'name': 'Aarav'},
            'c2': {'_id': 'c2', 'name': 'Diya'},
        }
        applications = [
            {
                '_id': 'a1',
                'job_id': 'job1',
                'candidate_id': 'c1',
                'status': 'SCREENING',
                'match_score': 82.0,
                'missing_skills': ['redis'],
                'stage_entered_at': now - timedelta(hours=60),
                'stage_history': [
                    {'status': 'APPLIED', 'changed_at': now - timedelta(hours=80)},
                    {'status': 'SCREENING', 'changed_at': now - timedelta(hours=60)},
                ],
                'scorecard': {'overall_rating': 4.5},
            },
            {
                '_id': 'a2',
                'job_id': 'job1',
                'candidate_id': 'c2',
                'status': 'SELECTED',
                'match_score': 90.0,
                'missing_skills': ['redis', 'docker'],
                'stage_entered_at': now - timedelta(hours=100),
                'stage_history': [
                    {'status': 'APPLIED', 'changed_at': now - timedelta(hours=120)},
                    {'status': 'SCREENING', 'changed_at': now - timedelta(hours=115)},
                    {'status': 'SHORTLISTED', 'changed_at': now - timedelta(hours=110)},
                    {'status': 'INTERVIEW', 'changed_at': now - timedelta(hours=105)},
                    {'status': 'SELECTED', 'changed_at': now - timedelta(hours=100)},
                ],
                'scorecard': {'overall_rating': 4.8},
            },
        ]

        metrics = analytics_mod.compute_operational_metrics(jobs, applications, candidates_by_id, now=now)
        self.assertEqual(metrics['active_jobs'], 1)
        self.assertEqual(metrics['stalled_count'], 1)
        self.assertEqual(metrics['stalled_applications'][0]['candidate_name'], 'Aarav')
        self.assertEqual(metrics['conversion_funnel']['applied_to_screening'], 100.0)
        self.assertEqual(metrics['conversion_funnel']['screening_to_shortlisted'], 50.0)
        self.assertEqual(metrics['conversion_funnel']['overall_hire_rate'], 50.0)
        self.assertEqual(metrics['top_missing_skills'][0]['skill'], 'redis')
        self.assertEqual(metrics['top_missing_skills'][0]['count'], 2)
        self.assertEqual(metrics['client_portfolio'][0]['client_name'], 'Zepto')

    def test_compute_stage_sla(self):
        now = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
        hours, stalled = applications_mod.compute_stage_sla(
            {'status': 'SHORTLISTED', 'stage_entered_at': now - timedelta(hours=50)},
            sla_hours=48,
            now=now,
        )
        self.assertEqual(hours, 50.0)
        self.assertTrue(stalled)


class TestAIFallbacks(unittest.TestCase):
    def test_provider_resolution_and_fallbacks(self):
        cfg = ai_service_mod.Config
        orig = (
            getattr(cfg, 'AI_PROVIDER', ''),
            getattr(cfg, 'GEMINI_API_KEY', None),
            getattr(cfg, 'GROQ_API_KEY', None),
            getattr(cfg, 'XAI_API_KEY', None),
        )
        try:
            cfg.AI_PROVIDER = ''
            cfg.GEMINI_API_KEY = None
            cfg.GROQ_API_KEY = None
            cfg.XAI_API_KEY = None
            self.assertIsNone(ai_service_mod.resolve_ai_provider())

            cfg.GROQ_API_KEY = 'gsk_test_123'
            self.assertEqual(ai_service_mod.resolve_ai_provider(), 'groq')

            cfg.GROQ_API_KEY = None
            cfg.XAI_API_KEY = 'xai-test-123'
            self.assertEqual(ai_service_mod.resolve_ai_provider(), 'grok')

            cfg.XAI_API_KEY = None
            rubric, source = ai_service_mod.generate_role_rubric(
                title='KAM Intern',
                description='Own startup accounts',
                required_skills=['Account Management', 'SQL'],
                min_experience_months=6,
                client_name='Weekday',
            )
            self.assertEqual(source, 'fallback')
            self.assertGreaterEqual(len(rubric['screening_questions']), 3)

            summary, h_source = ai_service_mod.generate_handoff_summary(
                job={'title': 'KAM Intern', 'client_name': 'Weekday'},
                candidate={'name': 'Nishant', 'total_experience_months': 6},
                application={'match_score': 88.0, 'matched_skills': ['account management'], 'missing_skills': ['sql']},
                scorecard={'recommendation': 'STRONG_YES', 'overall_rating': 4.67, 'call_notes': 'High agency'},
            )
            self.assertEqual(h_source, 'fallback')
            self.assertIn('Nishant', summary)
            self.assertIn('STRONG_YES', summary)
        finally:
            cfg.AI_PROVIDER, cfg.GEMINI_API_KEY, cfg.GROQ_API_KEY, cfg.XAI_API_KEY = orig


if __name__ == '__main__':
    unittest.main()
