from django.db import migrations
from core.demo_catalog import DEMO_CARS, DEMO_CONTRACTS, DEMO_NOTIFICATIONS, DEMO_USERS


def backfill_verified_demo_seed_keys(apps, schema_editor):
    CustomUser = apps.get_model('accounts', 'CustomUser')
    Car = apps.get_model('fleet', 'Car')
    RentalContract = apps.get_model('rentals', 'RentalContract')
    NotificationLog = apps.get_model('core', 'NotificationLog')

    for spec in DEMO_USERS:
        if CustomUser.objects.filter(demo_seed_key=spec['demo_seed_key']).exists():
            continue
        candidates = list(
            CustomUser.objects.filter(
                username=spec['username'],
                role=spec['role'],
                phone_number=spec['phone_number'],
                national_code=spec['national_code'],
                email__in=spec['legacy_emails'],
                is_staff=spec['is_staff'],
                is_superuser=spec['is_superuser'],
                demo_seed_key__isnull=True,
            ).values_list('pk', flat=True)[:2]
        )
        if len(candidates) == 1:
            CustomUser.objects.filter(pk=candidates[0], demo_seed_key__isnull=True).update(
                demo_seed_key=spec['demo_seed_key']
            )

    for spec in DEMO_CARS:
        if Car.objects.filter(demo_seed_key=spec['demo_seed_key']).exists():
            continue
        candidates = list(
            Car.objects.filter(
                brand__name=spec['brand_name'],
                model_name=spec['model_name'],
                year=spec['year'],
                demo_image=spec['demo_image'],
                pickup_address=spec['pickup_address'],
                demo_seed_key__isnull=True,
            ).values_list('pk', flat=True)[:2]
        )
        if len(candidates) == 1:
            Car.objects.filter(pk=candidates[0], demo_seed_key__isnull=True).update(
                demo_seed_key=spec['demo_seed_key']
            )

    for seed_key, user_key, car_key, _, _, _, _ in DEMO_CONTRACTS:
        demo_key = f'demo:contract:{seed_key}'
        stable_code = f'CR-{seed_key}'[:24]
        if RentalContract.objects.filter(demo_seed_key=demo_key).exists():
            continue
        user_pk = CustomUser.objects.filter(demo_seed_key=user_key).values_list('pk', flat=True).first()
        car_pk = Car.objects.filter(demo_seed_key=car_key).values_list('pk', flat=True).first()
        if not (user_pk and car_pk):
            continue
        candidates = list(
            RentalContract.objects.filter(
                contract_code=stable_code,
                customer_id=user_pk,
                car_id=car_pk,
                demo_seed_key__isnull=True,
            ).values_list('pk', flat=True)[:2]
        )
        if len(candidates) == 1:
            RentalContract.objects.filter(pk=candidates[0], demo_seed_key__isnull=True).update(
                demo_seed_key=demo_key
            )

    for notif in DEMO_NOTIFICATIONS:
        if NotificationLog.objects.filter(demo_seed_key=notif['demo_seed_key']).exists():
            continue
        user_pk = CustomUser.objects.filter(demo_seed_key=notif['user_seed_key']).values_list('pk', flat=True).first()
        if not user_pk:
            continue
        candidates = list(
            NotificationLog.objects.filter(
                event_key=notif['event_key'],
                recipient_id=user_pk,
                channel=notif['channel'],
                demo_seed_key__isnull=True,
            ).values_list('pk', flat=True)[:2]
        )
        if len(candidates) == 1:
            NotificationLog.objects.filter(pk=candidates[0], demo_seed_key__isnull=True).update(
                demo_seed_key=notif['demo_seed_key']
            )


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0006_customuser_demo_seed_key'),
        ('core', '0005_notificationlog_demo_seed_key'),
        ('fleet', '0007_car_demo_seed_key'),
        ('rentals', '0006_rentalcontract_demo_seed_key_rentalquote'),
    ]

    operations = [
        migrations.RunPython(backfill_verified_demo_seed_keys, migrations.RunPython.noop),
    ]
