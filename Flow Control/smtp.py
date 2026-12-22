import smtplib
from email.message import EmailMessage

def smtp_request(server_ip, port, sender, receiver):
    msg = EmailMessage()
    msg["Subject"] = "Test SMTP"
    msg["From"] = sender
    msg["To"] = receiver
    msg.set_content("SMTP Communication test.")
    try:
        with smtplib,SMTP(server_ip, port, timeout = 5) as server:
            server.set_debuglevel(1)
            server.send_message(msg)
        print("The message was sent successfully.")
    except Exception as e:
        print(f"SMTP error: {e}")
