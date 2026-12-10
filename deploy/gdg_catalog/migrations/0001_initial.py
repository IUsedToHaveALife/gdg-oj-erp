import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [('judge', '0152_deactivate_user_permission')]
    operations = [
        migrations.CreateModel(
            name='Tag',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.CharField(max_length=12, unique=True, verbose_name='mã tag',
                                         validators=[django.core.validators.RegexValidator('^[A-Z0-9]+$')])),
                ('label', models.CharField(max_length=200, verbose_name='tên tag')),
            ],
            options={'ordering': ('code',), 'verbose_name': 'tag bài tập', 'verbose_name_plural': 'tag bài tập'},
        ),
        migrations.CreateModel(
            name='ProblemMetadata',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('level', models.CharField(blank=True, choices=[
                    ('A', 'Nhớ'), ('B', 'Hiểu'), ('C', 'Vận dụng'), ('D', 'Phân tích'),
                    ('E', 'Đánh giá'), ('F', 'Đặc biệt'),
                ], db_index=True, max_length=1, verbose_name='mức độ nhận thức')),
                ('difficulty', models.PositiveSmallIntegerField(blank=True, choices=[
                    (1, 'Rất dễ'), (2, 'Dễ'), (3, 'Trung bình'), (4, 'Khá'), (5, 'Khó'), (6, 'Thử thách'),
                ], db_index=True, null=True, verbose_name='độ khó')),
                ('source_url', models.URLField(blank=True, verbose_name='liên kết nguồn')),
                ('source_note', models.CharField(blank=True, max_length=255, verbose_name='ghi chú nguồn')),
                ('problem', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,
                                                  related_name='gdg_metadata', to='judge.problem')),
                ('tags', models.ManyToManyField(blank=True, to='gdg_catalog.tag', verbose_name='tag')),
            ],
            options={'verbose_name': 'phân loại bài tập', 'verbose_name_plural': 'phân loại bài tập'},
        ),
    ]
