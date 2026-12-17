from django.contrib.auth.tokens import PasswordResetTokenGenerator


class EmailVerificationTokenGenerator(PasswordResetTokenGenerator):

    key_salt = "accounts.EmailVerificationTokenGenerator"

    def _make_hash_value(self, user, timestamp):

        return (
            super()._make_hash_value(user, timestamp)
            + str(user.email_verified_at)
        )


email_verification_token = EmailVerificationTokenGenerator()