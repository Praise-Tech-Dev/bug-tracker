
from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

User = get_user_model()


class RegisterForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            "placeholder": "Enter your email address"
        })
    )

    class Meta:
        model = User
        fields = ["username", "email"]

    def clean_email(self):
        email = self.cleaned_data["email"]

        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists.")

        return email


class LoginForm(forms.Form):
    identifier = forms.CharField(
        label="Username or email",
        widget=forms.TextInput(attrs={
            "placeholder": "Enter your username or email"
        })
    )

    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            "placeholder": "Enter your password"
        })
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()

        identifier = cleaned_data.get("identifier")
        password = cleaned_data.get("password")

        if not identifier or not password:
            return cleaned_data

        # First, try authenticating with the username.
        user = authenticate(
            self.request,
            username=identifier,
            password=password
        )

        # If that fails, check whether the identifier is an email.
        if user is None:
            matching_users = User.objects.filter(
                email__iexact=identifier
            )

            if matching_users.count() == 1:
                user = authenticate(
                    self.request,
                    username=matching_users.first().get_username(),
                    password=password
                )

        if user is None:
            raise ValidationError(
                "Invalid username/email or password."
            )

        self.user_cache = user
        return cleaned_data

    def get_user(self):
        return self.user_cache
