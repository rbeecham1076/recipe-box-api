# Authentication Verification

Date: January 1, 2027
Course: BE104
Project: Recipe Box API
Tested code commit: 612cf0f

## Environment

- macOS
- Python 3.9.6
- Werkzeug 3.1.9
- Flask: http://127.0.0.1:5000
- Database: recipes.db

## Goal 1: Registration and Login

Test account: be104_curl_1798854199
User ID: 5

Registration:
POST /register
HTTP 201 Created
{"message":"User registered successfully"}

Login:
POST /login
HTTP 200 OK
{"message":"Login successful","token":"[REDACTED]","user":{"id":5,"username":"be104_curl_1798854199"}}

Both requests succeeded using the same account.

## Goal 2: HTTP Status Codes

| Test | Expected | Actual | Result |
|---|---|---|---|
| Successful registration | 201 | 201 | PASS |
| Successful login | 200 | 200 | PASS |
| Duplicate username | 409 | 409 | PASS |
| Missing password | 400 | 400 | PASS |
| Incorrect password | 401 | 401 | PASS |
| Unknown username | 401 | 401 | PASS |

Duplicate registration:
{"error":"Username or email already exists"}

Missing password:
{"error":"Password is required"}

Incorrect password and unknown username:
{"error":"Invalid username or password"}

Both failed login cases returned identical error messages.

## Goal 3: Password Security

SQLite verification:
- User ID: 5
- Hash method: pbkdf2:sha256:600000
- Hash length: 102
- is_plaintext: 0

The stored password is hashed, not plaintext.

No tested registration or login response exposed
a password or password_hash field.

JWT and full password hash values are intentionally
redacted from this report.

## Conclusion

All six HTTP tests passed.
Password hashing was verified directly in SQLite.
No authentication code changes were required.
Existing JWT and recipe ownership protections
remain intact.
