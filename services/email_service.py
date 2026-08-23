import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from config import Config

logger = logging.getLogger('email_service')
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

def send_status_email(candidate_email, candidate_name, status, job_title="the position"):
    """
    Sends a real email to the candidate when their pipeline status changes.
    """
    if not candidate_email or not Config.MAIL_USERNAME or not Config.MAIL_PASSWORD:
        logger.warning(f"Skipping email to {candidate_email}. Missing credentials or email address.")
        return False
        
    subject = ""
    body = ""
    
    if status == 'INTERVIEW':
        subject = f"Interview Invitation: {job_title}"
        body = f"""Hello {candidate_name},

Congratulations! Your application for {job_title} stood out to our team, and we would love to invite you to an interview. 
Our recruitment team will be in touch shortly with the schedule.

Best regards,
HireLogic AI Talent Team"""

    elif status == 'REJECTED':
        subject = f"Update on your application for {job_title}"
        body = f"""Hello {candidate_name},

Thank you for taking the time to apply for {job_title}. While your background is impressive, we have decided to move forward with other candidates at this time.
We will keep your resume on file for future opportunities.

Best regards,
HireLogic AI Talent Team"""

    elif status == 'SELECTED':
        subject = f"Offer Details: {job_title}"
        body = f"""Hello {candidate_name},

We are thrilled to offer you the position of {job_title}! 
We were incredibly impressed by your skills and experience. An official offer letter with details will follow shortly.

Welcome to the team!
HireLogic AI Talent Team"""

    else:
        # Don't send emails for other status changes (like applied, reviewing) to avoid spam
        return True

    # Construct the email
    msg = MIMEMultipart()
    msg['From'] = Config.MAIL_USERNAME
    msg['To'] = candidate_email
    msg['Subject'] = subject
    msg.attach(MIMEText(body, 'plain'))

    try:
        # Connect to server and send
        server = smtplib.SMTP(Config.MAIL_SERVER, Config.MAIL_PORT)
        server.starttls()
        server.login(Config.MAIL_USERNAME, Config.MAIL_PASSWORD)
        server.send_message(msg)
        server.quit()
        logger.info(f"Successfully sent {status} email to {candidate_email}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email to {candidate_email}: {str(e)}")
        return False
