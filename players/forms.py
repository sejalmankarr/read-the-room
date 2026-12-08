from django import forms

from .names import MAX_LEN, InvalidName, clean_name


class NameForm(forms.Form):
    name = forms.CharField(
        label="Player name",
        max_length=60,  # hard server-side cap; real rules are in clean_name
        widget=forms.TextInput(
            attrs={
                "maxlength": MAX_LEN,
                "autocomplete": "nickname",
                "placeholder": "e.g. VibeHunter",
            }
        ),
    )

    def clean_name(self):
        try:
            return clean_name(self.cleaned_data["name"])
        except InvalidName as exc:
            raise forms.ValidationError(str(exc))
