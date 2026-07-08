# OTP Email Configuration Guide

## Problem
The OTP email service is failing because SMTP environment variables are not configured.

## Solution: Configure Gmail SMTP (Easiest Option)

### Step 1: Get Gmail App-Specific Password
1. Go to: https://myaccount.google.com/apppasswords
2. Sign in with your Google account
3. Select "Mail" and "Windows Computer"
4. Google will generate a 16-character app password
5. Copy this password

### Step 2: Update .env File
Open `backend/user-service/.env` and add/update these lines:

```
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=xxxx-xxxx-xxxx-xxxx
FROM_EMAIL=your-email@gmail.com
```

Replace:
- `your-email@gmail.com` with your actual Gmail address
- `xxxx-xxxx-xxxx-xxxx` with the 16-character app password

### Step 3: Restart User Service
1. Stop the running user-service (Ctrl+C)
2. Run: `cd backend\user-service && uvicorn app.main:app --reload --port 8000`
3. Wait for "Application startup complete"

### Step 4: Test OTP Flow
1. Go to http://localhost:5175/login
2. Enter your email: `your-email@gmail.com`
3. Click "次へ進む" (Next)
4. You should see the OTP input screen
5. Check your email for the 6-digit verification code

## Alternative Options

### Option B: Mailtrap (Alternative Email Service)
1. Sign up at: https://mailtrap.io
2. Create a testing inbox
3. Get your SMTP credentials from the Email Testing inbox
4. Update .env with the provided credentials

### Option C: Development Mock (No Email Sending)
For testing without sending real emails, use SMS mock:

```
# In .env
SMTP_HOST=mock-disabled
SMS_PROVIDER=mock
```

Then in `backend/user-service/app/routes/user_routes.py`, temporarily modify the send-otp endpoint to use mock:

```python
# Add this to your send-otp endpoint for testing
otp = generate_otp()
hashed_otp = hash_otp(otp)
print(f"[MOCK OTP] Code for {identifier}: {otp}")  # Check terminal for code
```

## Troubleshooting

### Error: "SMTP_HOST not configured"
- Add `SMTP_HOST=smtp.gmail.com` to .env
- Restart user-service

### Error: "SMTP Authentication failed"
- Check username/password are correct
- For Gmail: ensure you're using the app-specific password (not your regular password)
- For Gmail: ensure 2FA is enabled on your Google account

### Error: "Connection timed out"
- Firewall might be blocking port 587
- Try port 465 (SSL) instead:
  - Add `SMTP_PORT=465` to .env
  - Modify email_service.py to use SMTP_SSL instead of SMTP + starttls

### Check User-Service Logs
When you try to send OTP, check the terminal where user-service is running. It should show:
- `[EMAIL SENT] OTP sent to your-email@gmail.com` (Success)
- Or detailed error message with what went wrong

## Complete Working .env Example

```
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=jaiganesh.j@gmail.com
SMTP_PASSWORD=xxxx-xxxx-xxxx-xxxx
FROM_EMAIL=jaiganesh.j@gmail.com
SMS_PROVIDER=mock
DATABASE_URL=sqlite:///./users.db
JWT_SECRET=your-secret-key
JWT_ALGORITHM=HS256
```

After configuration, server restart is NOT optional - it IS required because the .env is loaded at startup.
