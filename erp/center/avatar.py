from io import BytesIO

from django import forms
from PIL import Image, ImageOps, UnidentifiedImageError


class TutorAvatarField(forms.FileField):
    def clean(self, data, initial=None):
        upload = super().clean(data, initial)
        if not upload:
            return None
        if upload.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Ảnh đại diện tối đa 5 MB.")

        try:
            with Image.open(upload, formats=("JPEG", "PNG", "WEBP")) as image:
                if image.width * image.height > 20_000_000:
                    raise forms.ValidationError("Ảnh có kích thước quá lớn.")
                portrait = ImageOps.fit(ImageOps.exif_transpose(image).convert("RGB"), (512, 512),
                                        method=Image.Resampling.LANCZOS)
                output = BytesIO()
                portrait.save(output, format="WEBP", quality=82)
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
            raise forms.ValidationError("Chọn ảnh JPEG, PNG hoặc WebP hợp lệ.")
        return output.getvalue()


class TutorAvatarForm(forms.ModelForm):
    avatar_upload = TutorAvatarField(label="Ảnh đại diện", required=False, help_text="JPEG, PNG hoặc WebP, tối đa 5 MB.",
                                    widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))
    remove_avatar = forms.BooleanField(label="Xóa ảnh đại diện", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.avatar:
            self.fields.pop("remove_avatar", None)

    def clean(self):
        data = super().clean()
        if data.get("avatar_upload") and data.get("remove_avatar"):
            self.add_error("remove_avatar", "Chọn thay ảnh hoặc xóa ảnh.")
        return data

    def save(self, commit=True):
        upload = self.cleaned_data.get("avatar_upload")
        if upload:
            self.instance.avatar = upload
        elif self.cleaned_data.get("remove_avatar"):
            self.instance.avatar = None
        return super().save(commit=commit)
