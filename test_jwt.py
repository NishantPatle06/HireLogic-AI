import requests

# 1. Login with the user we created earlier
login_data = {
    "email": "testjwt@gmail.com",
    "password": "password123",
}
resp = requests.post("http://127.0.0.1:5000/api/auth/login", json=login_data)
print("Login:", resp.status_code, resp.text)

if resp.status_code == 200:
    token = resp.json()['token']
    
    # 2. Get Jobs
    headers = {"Authorization": f"Bearer {token}"}
    jobs_resp = requests.get("http://127.0.0.1:5000/api/jobs/", headers=headers)
    print("Jobs GET:", jobs_resp.status_code, jobs_resp.text)
