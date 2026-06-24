import os


def send_otp_sms(to_phone: str, otp: str):
    provider = os.getenv("SMS_PROVIDER", "mock").lower()

    if provider == "mock":
        # Development fallback: expose OTP in server logs when real SMS is not configured.
        print(f"[MOCK SMS] Verification code for {to_phone}: {otp}")
        return

    if provider == "twilio":
        account_sid = os.getenv("TWILIO_ACCOUNT_SID")
        auth_token = os.getenv("TWILIO_AUTH_TOKEN")
        from_number = os.getenv("TWILIO_FROM_NUMBER")

        if not account_sid or not auth_token or not from_number:
            raise RuntimeError("Twilio environment variables are not configured")

        from twilio.base.exceptions import TwilioRestException
        from twilio.rest import Client

        client = Client(account_sid, auth_token)

        try:
            client.messages.create(
                body=f"Your verification code is: {otp}. It expires in 5 minutes.",
                from_=from_number,
                to=to_phone,
            )
        except TwilioRestException as exc:
            # Include Twilio error code/message so API caller can diagnose configuration issues.
            raise RuntimeError(f"Twilio error {exc.code}: {exc.msg}") from exc
        return

    raise RuntimeError(f"Unsupported SMS_PROVIDER: {provider}")