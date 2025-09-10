from django.core.management.base import BaseCommand
from django.core.mail import send_mail

class Command(BaseCommand):
    help = 'Sends a test email using SMTP configuration'

    def handle(self, *args, **kwargs):
        subject = 'test email'
        message = 'this is a test email from the inorental project.'
        from_email = 'inorental@gmail.com'
        recipient_list = ['behzad.b.i.g@gmail.com']  # test email

        try:
            send_mail(subject, message, from_email, recipient_list)
            self.stdout.write(self.style.SUCCESS('✅ email sent successfully.'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'❌ email not sent {e}'))
