# گزارش نهایی پروژه پایانی درس طراحی سیستم‌های تحت وب

**عنوان پروژه:** سامانه جامع مدیریت، رزرواسیون و اجاره آنلاین خودرو (Car Rental Management System)  
**توسعه‌دهندگان (Pair Programming):**  
- **سروش حامدی** (`SoroushHamedi-Net`)  
- **نورا نورس‌فرد** (`Noora-NF`)  

**پشته فناوری:** Python 3.14 · Django 5.1 · PostgreSQL 18 · Bootstrap 5.3 RTL · Vazirmatn · JavaScript (Fetch API / AJAX) · Leaflet.js & OpenStreetMap · Chart.js  
**وضعیت تکمیل:** فازهای ۱، ۲، ۳ و ۴ + تمامی قابلیت‌های امتیازی (Bonus Features)  

---

> **چکیده مدیریتی:**  
> سامانه رزرواسیون و اجاره خودرو یک وب‌اپلیکیشن ماژولار مبتنی بر معماری MTV جنگو است که چرخه کامل اجاره خودرو — از ثبت‌نام و احراز هویت ایمیلی/پیامکی مشتری، جستجو و فیلتر لحظه‌ای ناوگان با نقشه موقعیت تحویل، تا ثبت درخواست رزرو بدون تداخل زمانی، بررسی و تأیید/رد اتمیک توسط مدیر، بازرسی بازگشت خودرو و ارسال خودکار اعلان‌های ایمیل و پیامک — را با استانداردهای امنیتی و مهندسی نرم‌افزار پیاده‌سازی می‌کند.

---

## ۱. نمودار فرآیندهای وب‌سایت (Process Diagram)

در طراحی این سامانه، چهار فرآیند کلیدی و غیربدیهی کسب‌وکار پیش از پیاده‌سازی به صورت کامل مدل‌سازی شده‌اند تا مرز مسئولیت میان **مشتری (Customer)**، **مدیر سامانه (Manager)**، **هسته پردازش جنگو (Django Core)** و **پایگاه‌داده (PostgreSQL)** شفاف باشد. تمامی نمودارها در رزولوشن بالا (`3X Retina PNG`) تولید و در ادامه آورده شده‌اند.

### ۱.۱. فرآیند ۱: ثبت درخواست اجاره خودرو و بررسی هوشمند تداخل زمانی و موجودی
- **هدف:** دریافت بازه تاریخی رزرو از مشتری، اعتبارسنجی محدودیت‌های زمانی (عدم انتخاب تاریخ گذشته، حداکثر ۳۰ روز اجاره، حداکثر ۱۸۰ روز پیش‌خرید و سقف ۳ درخواست همزمان در انتظار)، کنترل وضعیت تعمیرگاه و بررسی تداخل زمانی با رزروهای فعال (`PENDING` / `APPROVED`).
- **نقش‌های درگیر:** مشتری، موتور اعتبارسنجی (`RentalRequestForm` و `RentalContract.clean()`)، پایگاه‌داده PostgreSQL.
- **نقاط تصمیم و مدیریت خطا:** در صورت خطای تاریخ، وضعیت `MAINTENANCE` یا هم‌پوشانی بازه، عملیات با `ValidationError` متوقف شده و پیام خطای دقیق فارسی نمایش داده می‌شود؛ در غیر این صورت، قرارداد با کد یکتای `CR-XXXXXXXX` و مبلغ اسنپ‌شات‌شده در وضعیت `PENDING` ثبت و اعلان‌های ایمیل و پیامک صادر می‌شوند.

![نمودار فرآیند ۱: ثبت درخواست اجاره خودرو](diagrams/process_1_rental_request.png)

### ۱.۲. فرآیند ۲: بررسی، تأیید یا رد درخواست اجاره توسط مدیر، صدور قرارداد و ارسال اعلان
- **هدف:** ایجاد کارتابل تصمیم‌گیری مدیر برای بررسی درخواست‌های معلق، درج یادداشت مدیریتی و پیشگیری از تداخل همزمان (Race Condition) هنگام تأیید نهایی.
- **نقش‌های درگیر:** مدیر سامانه، سیستم کنترل دسترسی و تراکنش (`transaction.atomic` + `select_for_update`), مشتری.
- **نقاط تصمیم و مدیریت خطا:** کنترل وضعیت اولیه (`PENDING`)، قفل سطر خودرو و قرارداد در پایگاه‌داده و بررسی مجدد تداخل تاریخی پیش از تغییر وضعیت به `APPROVED` یا `REJECTED`. پس از ثبت تصمیم، وضعیت خودرو همگام‌سازی شده و ایمیل و پیامک رسمی شامل آدرس تحویل (در صورت تأیید) یا `manager_note` (در صورت رد) برای مشتری ارسال می‌شود.

![نمودار فرآیند ۲: بررسی و تأیید درخواست توسط مدیر](diagrams/process_2_manager_review.png)

### ۱.۳. فرآیند ۳: لغو درخواست اجاره توسط مشتری و آزادسازی منابع سیستم
- **هدف:** امکان انصراف مشتری از درخواست‌های معلق یا تأییدشده پیش از رسیدن موعد تحویل (`start_date`) و آزادسازی فوری بازه زمانی خودرو.
- **نقش‌های درگیر:** مشتری، هسته اعتبارسنجی لغو (`cancel_rental_request_view`), مدیر ناوگان.
- **نقاط تصمیم و مدیریت خطا:** اعمال درخواست صرفاً از طریق `POST`، احراز مالکیت قرارداد (صدور خطای `403` و ثبت رویداد در لاگ امنیتی در صورت تلاش کاربر غیرمالک)، بررسی وضعیت مجاز (`PENDING` / `APPROVED`) و شرط `start_date > today`. پس از لغو، وضعیت قرارداد به `CANCELLED` تغییر کرده، وضعیت خودرو مجدداً همگام‌سازی و اعلان لغو ارسال می‌شود.

![نمودار فرآیند ۳: لغو درخواست اجاره توسط مشتری](diagrams/process_3_cancellation.png)

### ۱.۴. فرآیند ۴: بازگشت خودرو، بازرسی فنی و مدیریت چرخه وضعیت تعمیرگاه
- **هدف:** ثبت بازگشت فیزیکی خودرو در پایان دوره اجاره، انجام بازرسی ظاهری/فنی و تعیین وضعیت عملیاتی بعدی خودرو در ناوگان (`AVAILABLE` یا `MAINTENANCE`).
- **نقش‌های درگیر:** مشتری، مدیر / کارشناس فنی ناوگان، هسته سیستم.
- **نقاط تصمیم و مدیریت خطا:** فقط قراردادهای در وضعیت `APPROVED` مجاز به ثبت بازگشت هستند. در صورت ثبت نیاز به سرویس، وضعیت خودرو به `MAINTENANCE` تغییر یافته و امکان رزرو مجدد تا زمان خروج از تعمیرگاه مسدود می‌شود؛ در صورت سلامت کامل، خودرو در صورت نبود قرارداد فعال همزمان به وضعیت `AVAILABLE` بازمی‌گردد و قرارداد با وضعیت `COMPLETED` بسته شده و اعلان اتمام قرارداد ارسال می‌شود.

![نمودار فرآیند ۴: بازگشت خودرو و مدیریت تعمیرگاه](diagrams/process_4_vehicle_return.png)

---

## ۲. توضیح فرآیندهای وب‌سایت به تفکیک وب‌اپلیکیشن

معماری پروژه بر پایه اصل جداسازی وظایف (Separation of Concerns) به چهار اپلیکیشن مستقل و همکار تقسیم شده است:

### ۲.۱. اپلیکیشن `accounts` (مدیریت کاربران، احراز هویت و داشبوردها)
- **ثبت‌نام و ورود امن:** ثبت‌نام مشتریان جدید با اجبار نقش `CUSTOMER` در لایه فرم (پیشگیری از دستکاری پارامتر نقش)، نرمال‌سازی خودکار ارقام فارسی/عربی به ASCII، اعتبارسنجی الگوریتم کنترلی ۱۰ رقمی کد ملی ایران، و ورود با گزینه «مرا به خاطر بسپار» (`remember_me`) جهت تنظیم انقضای سشن به ۱۴ روز یا پایان نشست مرورگر.
- **تأیید ایمیل و کد پیامکی (OTP):** صدور خودکار توکن تصادفی امن و لینک تأیید ایمیل بلافاصله پس از ثبت‌نام، امکان ارسال مجدد با محدودیت زمانی ۶۰ ثانیه (Rate Limiting)، و احراز شماره همراه با کد ۶ رقمی OTP (انقضای ۱۰ دقیقه‌ای، سقف ۵ تلاش ناموفق و باطل‌سازی خودکار پس از عبور از حد مجاز).
- **گروه‌ها و مجوزهای جنگو (RBAC):** همگام‌سازی خودکار گروه‌های `Managers` و `Customers` با نقش کاربر از طریق سیگنال‌های `post_save` و `post_migrate`.
- **داشبوردهای اختصاصی:** مسیریاب هوشمند `/accounts/dashboard/` برای هدایت مدیران به داشبورد اجرایی مدیر (آمار ناوگان، نمودارهای Chart.js، صف فوری قراردادها و ممیزی اعلان‌ها) و مشتریان به داشبورد کاربری مشتری (شاخص‌های مالی، وضعیت تأیید ایمیل/موبایل، رزروهای اخیر، اعلان‌ها و خودروهای اخیراً مشاهده‌شده).

### ۲.۲. اپلیکیشن `fleet` (مدیریت ناوگان، برندها، جستجو و نقشه تحویل)
- **نمایش و فیلتر پیشرفته ناوگان:** صفحه‌بندی نتایج (۶ خودرو در هر صفحه)، فیلتر همزمان بر اساس برند، نام/مدل، محدوده قیمت روزانه (`min_price` و `max_price` همراه با اسلایدر تعاملی)، حداقل ظرفیت سرنشین و بازه تاریخی آزاد بودن خودرو.
- **تغییر آنی و بدون بارگذاری مجدد (AJAX/Fetch):** اعمال فیلترها، تغییر صفحه، تغییر مرتب‌سازی (`newest`، `price_asc`، `price_desc`) و جابه‌جایی میان نمای شبکه‌ای و لیستی از طریق `fetch()` و به‌روزرسانی بخشی از صفحه با حفظ کامل سازگاری بدون جاوااسکریپت.
- **حافظه نشست و کوکی کاربر:** ذخیره خودکار آخرین جستجو در سشن (`last_search`) برای پیش‌پرکردن فرم رزرو، ثبت تا ۴ خودروی اخیراً مشاهده‌شده (`recently_viewed_cars`)، و نگهداری ترجیحات نما و مرتب‌سازی در کوکی‌های امن `HttpOnly`.
- **موقعیت‌یابی جغرافیایی با Leaflet.js:** نمایش آدرس و موقعیت دقیق تحویل خودرو روی نقشه OpenStreetMap در صفحه جزئیات، و انتخاب تعاملی مختصات (`latitude`, `longitude`) با کلیک یا کشیدن نشانگر در فرم ثبت/ویرایش خودرو توسط مدیر.
- **حفاظت یکپارچگی داده:** جلوگیری از انتقال خودرو به تعمیرگاه در صورت وجود قرارداد تأییدشده فعال/آینده (هم در فرم‌های کاربری و هم در `CarAdmin`) و مسدودسازی حذف خودروها یا برندهای دارای قرارداد با `PROTECT`.

### ۲.۳. اپلیکیشن `rentals` (چرخه کامل قراردادها و کنترل تداخل زمانی)
- **ثبت درخواست و پیش‌فاکتور لحظه‌ای:** بررسی لحظه‌ای آزاد بودن بازه زمانی و محاسبه نرخ کل پیش از ارسال فرم از طریق اندپوینت JSON (`/rentals/api/check-availability/`).
- **اعتبارسنجی چندلایه و اتمیک:** اعمال همزمان محدودیت‌های ۳۰ روز حداکثر مدت قرارداد، ۱۸۰ روز افق رزرو آینده، سقف ۳ درخواست `PENDING` همزمان برای هر مشتری، و قفل تراکنشی (`select_for_update`) در لحظه ثبت درخواست و بررسی مدیر.
- **گردش‌کار کامل وضعیت‌ها:** مدیریت تغییر وضعیت‌های `PENDING` ← `APPROVED` / `REJECTED` / `CANCELLED` ← `COMPLETED` به همراه همگام‌سازی خودکار وضعیت عملیاتی خودرو (`RentalContract.sync_car_status`) و ارسال اعلان ایمیل و پیامک در هر مرحله.

### ۲.۴. اپلیکیشن `core` (هسته مشترک، سرویس اعلان، لاگینگ و مدیریت خطا)
- **سرویس متمرکز اعلان (`core/notifications.py`):** ارسال ایمیل از طریق `django.core.mail` (با بک‌اند کنسول در حالت توسعه محلی و پشتیبانی SMTP از طریق `.env`) و شبیه‌سازی پیامک همراه با ثبت تمامی سوابق در مدل `NotificationLog`.
- **بنر حالت تست محلی:** نمایش پیوند مستقیم تأیید ایمیل و کد ۶ رقمی OTP در محیط `DEBUG=True` برای تسهیل آزمایش و ارائه.
- **میدل‌ویر و لاگینگ جامع:** ثبت تمامی درخواست‌های HTTP، خطاهای `4xx`/`5xx`، درخواست‌های کند (بیش از ۱۰۰۰ میلی‌ثانیه) و استثناهای کنترل‌نشده در فایل‌های `logs/app.log`، `logs/errors.log` و `logs/security.log`.
- **کنترلرهای اختصاصی خطا و اطلاعیه کوکی:** ارائه صفحات فارسی و هم‌راستا با سیستم طراحی برای خطاهای `403` و `404` و مدیریت کوکی پذیرش قوانین (`cookie_consent`).

---

## ۳. توضیح مدل‌ها و روابط بین آن‌ها

پایگاه‌داده پروژه بر روی **PostgreSQL** پیاده‌سازی شده و شامل ۶ مدل اصلی در چهار اپلیکیشن است. برای حفظ سوابق مالی و حقوقی قراردادها، روابط حساس با سیاست `on_delete=models.PROTECT` محافظت شده‌اند و نرخ روزانه در لحظه عقد قرارداد اسنپ‌شات می‌شود.

| اپلیکیشن | نام مدل | کلیدهای خارجی و روابط | سیاست حذف (`on_delete`) | نقش کلیدی در سامانه |
| :--- | :--- | :--- | :--- | :--- |
| `accounts` | `CustomUser` | ارث‌بری از `AbstractUser`، گروه‌های `Group` | — | نگهداری هویت، نقش (`CUSTOMER`/`MANAGER`)، شماره همراه یکتا، کد ملی و وضعیت تأیید ایمیل/موبایل |
| `accounts` | `VerificationToken` | `user` ← `CustomUser` (`verification_tokens`) | `CASCADE` | مدیریت توکن‌های زمان‌دار و یک‌بارمصرف تأیید ایمیل (۲۴ ساعت) و OTP پیامکی (۱۰ دقیقه، سقف ۵ خطا) |
| `fleet` | `CarBrand` | — | — | نگهداری برندهای خودروسازی، کشور سازنده و لوگوی برند |
| `fleet` | `Car` | `brand` ← `CarBrand` (`cars`)<br>`created_by` ← `CustomUser` (`registered_cars`) | `brand`: `PROTECT`<br>`created_by`: `SET_NULL` | نگهداری مشخصات فنی، نرخ روزانه، وضعیت (`AVAILABLE`/`RENTED`/`MAINTENANCE`) و مختصات نقشه تحویل |
| `rentals` | `RentalContract` | `customer` ← `CustomUser` (`rentals`)<br>`car` ← `Car` (`rental_contracts`)<br>`reviewed_by` ← `CustomUser` (`reviewed_contracts`) | `customer`: `PROTECT`<br>`car`: `PROTECT`<br>`reviewed_by`: `SET_NULL` | ثبت کد یکتای `CR-XXXXXXXX`، بازه زمانی، `daily_rate_snapshot`، مبلغ کل و وضعیت چرخه قرارداد |
| `core` | `NotificationLog` | `recipient` ← `CustomUser` (`notifications`) | `CASCADE` | ثبت تاریخچه کامل اعلان‌های ایمیلی و پیامکی به همراه وضعیت موفقیت ارسال (`is_sent`) |

### نکات کلیدی طراحی مدل‌ها و منطق اعتبارسنجی
1. **`CustomUser` (`accounts/models.py`):** فیلد `phone_number` یکتا (`unique=True`) تعریف شده و ویژگی‌های `is_manager` و `is_customer` دسترسی سریع به نقش کاربر را فراهم می‌کنند.
2. **`VerificationToken` (`accounts/models.py`):** دارای فیلد `failed_attempts` (پیش‌فرض ۰) و متدهای `is_valid()` و `register_failed_attempt()` است که پس از ۵ تلاش اشتباه (`MAX_OTP_ATTEMPTS = 5`) توکن را به صورت خودکار باطل می‌کند.
3. **`Car` و `CarBrand` (`fleet/models.py`):** فیلدهای `latitude` و `longitude` با پیش‌فرض مرکز تهران (`35.6892, 51.3890`) و اعتبارسنجی حجم تصویر تا ۵ مگابایت (`validate_image_size`) تعریف شده‌اند. در `Car.Meta` مجوز سفارشی `can_manage_fleet` تعریف شده است.
4. **`RentalContract` (`rentals/models.py`):**
   - دارای ایندکس مرکب `rental_overlap_idx` روی `(car, status, start_date, end_date)` جهت تسریع کوئری‌های تشخیص تداخل زمانی.
   - مجوزهای سفارشی `can_review_rental` و `can_complete_rental` در `Meta.permissions`.
   - ثبت `daily_rate_snapshot` و محاسبه خودکار `total_price` در `_populate_pricing()` (فراخوانی‌شده در `clean_fields` و `save`) تا تغییرات بعدی قیمت خودرو بر قراردادهای قبلی اثر نگذارد.
   - اعتبارسنجی جامع در `clean()` شامل بررسی تاریخ شروع، سقف ۳۰ روز اجاره (`MAX_RENTAL_DAYS`)، سقف ۱۸۰ روز رزرو آینده (`MAX_ADVANCE_DAYS`)، وضعیت `MAINTENANCE` خودرو و عدم تداخل زمانی بازه‌ها (با اجازه تحویل و عودت هم‌روز در مرز بازه‌ها).
   - فراخوانی خودکار `RentalContract.sync_car_status(self.car)` پس از ذخیره قرارداد جهت به‌روزرسانی وضعیت خودرو بین `RENTED` و `AVAILABLE`.

---

## ۴. معرفی Managerها و دلیل تعریف آن‌ها

در تمامی مدل‌های پروژه از الگوی استاندارد **`QuerySet` زنجیره‌پذیر + `Manager.from_queryset`** (و `UserManager` سفارشی برای مدل کاربر) استفاده شده است. این طراحی علاوه بر جلوگیری از تکرار منطق فیلتر در نماها و فرم‌ها (اصل DRY)، مانع از بروز خطاهای N+1 در کوئری‌ها و تضاد در منطق تداخل زمانی می‌شود.

### ۴.۱. `CustomUserQuerySet` و `CustomUserManager` (`accounts/models.py`)
- **متدها:** `customers()`، `managers()`، `verified_emails()`، `verified_phones()`، `active_users()` و بازنویسی `create_superuser()` (برای تنظیم خودکار `role='MANAGER'`).
- **دلیل تعریف:** تفکیک صریح مشتریان از مدیران (در نظر گرفتن سوپریوزرها در کنار `role='MANAGER'`)، محاسبه دقیق آمار مشتریان در داشبورد مدیر (`CustomUser.objects.customers().count()`)، و فیلتر سریع کاربران دارای ایمیل یا موبایل تأییدشده بدون تکرار شروط `Q(...)` در سراسر پروژه.

### ۴.۲. `VerificationTokenQuerySet` و `VerificationTokenManager` (`accounts/models.py`)
- **متدها:** `valid()`، `expired()`، `for_user(user)`، `by_type(token_type)`.
- **دلیل تعریف:** متمرکز کردن منطق اعتبار توکن‌ها (بررسی همزمان `is_used=False`، کمتر بودن `failed_attempts` از ۵، و نگذشتن زمان انقضا `expires_at__gt=timezone.now()`) در یک نقطه واحد تا نماهای تأیید ایمیل و پیامک OTP نتوانند توکن منقضی یا قفل‌شده را معتبر تشخیص دهند.

### ۴.۳. `CarBrandQuerySet` و `CarBrandManager` (`fleet/models.py`)
- **متدها:** `with_car_count()`، `with_available_car_count()`.
- **دلیل تعریف:** محاسبه بهینه تعداد کل خودروها و خودروهای آماده تحویل هر برند با یک کوئری `annotate(Count(...))` در سطح پایگاه‌داده (استفاده‌شده در صفحه اصلی) و جلوگیری از اجرای کوئری‌های جداگانه به ازای هر برند.

### ۴.۴. `CarQuerySet` و `CarManager` (`fleet/models.py`)
- **متدها:** `available()`، `in_maintenance()`، `rented()`، `by_brand(brand_id)`، `min_capacity(capacity)`، `price_range(min_price=None, max_price=None)`، `search(query)`، `available_for_dates(start_date, end_date)`، `with_related()`.
- **دلیل تعریف:**
  - `with_related()` با `select_related('brand', 'created_by')` مشکل N+1 Query را در لیست ناوگان، داشبورد و جزئیات خودرو به‌کلی برطرف می‌کند.
  - `available_for_dates()` خودروهای در تعمیرگاه یا دارای رزرو هم‌پوشان (`PENDING`/`APPROVED`) را در یک زیرکوئری بهینه حذف می‌کند.
  - متدهای زنجیره‌پذیر `by_brand`، `search`، `price_range` و `min_capacity` امکان ترکیب پویا و خوانای فیلترهای جستجو و فیلتر محدوده قیمت را در `car_list_view` فراهم می‌کنند.

### ۴.۵. `RentalContractQuerySet` و `RentalContractManager` (`rentals/models.py`)
- **متدها:** `pending()`، `approved()`، `rejected()`، `cancelled()`، `completed()`، `active_holds()`، `active_blocking()`، `overlapping_dates(start_date, end_date)`، `overlapping(car, start_date, end_date, exclude_pk=None)`، `overlapping_for_car(...)`، `active_approved_on(car, on_date, exclude_pk=None)`، `for_customer(user)`، `cancellable()`، `pending_count_for_customer(user)`، `with_related()`.
- **دلیل تعریف:**
  - یکسان‌سازی کامل منطق تشخیص هم‌پوشانی زمانی (`start_date__lt=end_date, end_date__gt=start_date`) در چهار نقطه حساس: فیلتر ناوگان، API بررسی لحظه‌ای، اعتبارسنجی مدل/فرم مشتری و قفل تراکنشی تایید مدیر.
  - `with_related()` با `select_related('car', 'car__brand', 'customer', 'reviewed_by')` از اجرای کوئری‌های تکراری در جداول داشبوردها و لیست قراردادها جلوگیری می‌کند.
  - `cancellable()` و `pending_count_for_customer()` قوانین کسب‌وکار لغو و سقف ۳ درخواست معلق را به صورت استاندارد در دسترس قرار می‌دهند.

### ۴.۶. `NotificationLogQuerySet` و `NotificationLogManager` (`core/models.py`)
- **متدها:** `sent()`، `failed()`، `by_channel(channel)`، `for_user(user)`، `recent(limit=20)`.
- **دلیل تعریف:** بازیابی سریع و تمیز تاریخچه اعلان‌های ایمیلی/پیامکی هر کاربر در داشبورد مشتری و گزارش ممیزی کلی اعلان‌های موفق و ناموفق در داشبورد مدیر.

---

## ۵. معرفی Viewهای تعریف‌شده

تمامی نماهای پروژه با رعایت اصول کنترل دسترسی (تفکیک احراز هویت با `@login_required`/`LoginRequiredMixin` و تفکیک مجوزهای واقعی با `@permission_required`/`PermissionRequiredMixin` و `@manager_required`) طراحی شده‌اند.

### ۵.۱. نماهای اپلیکیشن `accounts` (`accounts/views.py`)

| نام View | مسیر URL | متدها | سطح دسترسی / مجوز | خروجی (Template / Response) | شرح وظیفه |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `register_view` | `/accounts/register/` | `GET`, `POST` | عمومی (کاربران واردنشده) | `accounts/register.html` یا Redirect به `core:home` | ثبت‌نام مشتری با نقش `CUSTOMER`، ورود خودکار و صدور ایمیل تأیید |
| `login_view` | `/accounts/login/` | `GET`, `POST` | عمومی (کاربران واردنشده) | `accounts/login.html` یا Redirect امن `next` | احراز هویت کاربر، اعمال `remember_me` و ثبت لاگ امنیتی ورود |
| `logout_view` | `/accounts/logout/` | `POST` | عمومی / واردشده | Redirect به `core:home` | خروج امن با متد `POST` جهت محافظت در برابر CSRF و ثبت لاگ خروج |
| `profile_view` | `/accounts/profile/` | `GET`, `POST` | `@login_required` | `accounts/profile.html` | نمایش و ویرایش مشخصات کاربری و بازنشانی وضعیت تأیید در صورت تغییر ایمیل/شماره |
| `verify_email_view` | `/accounts/verify-email/<token>/` | `GET` | دارای توکن معتبر ایمیل | Redirect به `profile` یا `login` | بررسی اعتبار و انقضای توکن، فعال‌سازی `is_email_verified` و باطل‌کردن توکن |
| `resend_email_verification_view` | `/accounts/resend-email-verification/` | `POST` | `@login_required` | Redirect امن به `next` یا `profile` | ارسال مجدد لینک تأیید ایمیل با محدودیت زمانی ۶۰ ثانیه (ضد سوءاستفاده) |
| `verify_sms_view` | `/accounts/verify-sms/` | `GET`, `POST` | `@login_required` | `accounts/verify_sms.html` یا Redirect | صدور کد ۶ رقمی OTP پیامکی و اعتبارسنجی با نرمال‌سازی ارقام و سقف ۵ خطا |
| `dashboard_redirect_view` | `/accounts/dashboard/` | `GET` | `@login_required` | Redirect بر اساس نقش | هدایت خودکار مدیران به داشبورد مدیر و مشتریان به داشبورد مشتری |
| `CustomerDashboardView` | `/accounts/dashboard/customer/` | `GET` | `LoginRequiredMixin` | `accounts/customer_dashboard.html` | نمایش KPI مالی و قراردادی، وضعیت تأییدها، رزروها، اعلان‌ها و بازدیدهای اخیر |
| `ManagerDashboardView` | `/accounts/dashboard/manager/` | `GET` | `LoginRequiredMixin` + `PermissionRequiredMixin` (`fleet.can_manage_fleet`, `rentals.can_review_rental`) | `accounts/manager_dashboard.html` | داشبورد اجرایی مدیر با شاخص‌های ناوگان و درآمد، نمودار Chart.js، صف معلق و ممیزی اعلان‌ها |

### ۵.۲. نماهای اپلیکیشن `fleet` (`fleet/views.py`)

| نام View | مسیر URL | متدها | سطح دسترسی / مجوز | خروجی (Template / Response) | شرح وظیفه |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `car_list_view` | `/fleet/` | `GET` | عمومی | `fleet/car_list.html` یا `JsonResponse` (AJAX) | لیست صفحه‌بندی‌شده ناوگان، فیلتر محدوده قیمت و تاریخ، سشن `last_search` و کوکی نمایش/مرتب‌سازی |
| `car_detail_view` | `/fleet/<pk>/` | `GET` | عمومی | `fleet/car_detail.html` | مشخصات کامل خودرو، نقشه تحویل Leaflet، فرم رزرو با تاریخ‌های سشن و پیش‌فاکتور زنده |
| `manager_car_list_view` | `/fleet/manager/` | `GET` | `@manager_required` + `fleet.can_manage_fleet` | `fleet/manager_car_list.html` | پنل جدولی مدیریت ناوگان همراه با آمار تجمیعی و فرم تغییر سریع وضعیت |
| `car_create_view` | `/fleet/manager/create/` | `GET`, `POST` | `@manager_required` + `fleet.add_car` | `fleet/car_form.html` یا Redirect | افزودن خودروی جدید با انتخاب مختصات روی نقشه تعاملی و آپلود تصویر |
| `car_update_view` | `/fleet/manager/<pk>/edit/` | `GET`, `POST` | `@manager_required` + `fleet.change_car` | `fleet/car_form.html` یا Redirect | ویرایش اطلاعات خودرو، مختصات تحویل و اعتبارسنجی تداخل تغییر وضعیت |
| `car_status_change_view` | `/fleet/manager/<pk>/status/` | `POST` | `@manager_required` + `fleet.change_car` | Redirect به `manager_car_list` | تغییر سریع وضعیت عملیاتی خودرو با قفل اتمیک و منع تعمیرگاه برای خودروی دارای رزرو فعال |
| `car_delete_view` | `/fleet/manager/<pk>/delete/` | `POST` | `@manager_required` + `fleet.delete_car` | Redirect به `manager_car_list` | حذف خودرو با مدیریت خطای `ProtectedError` برای خودروهای دارای قرارداد |
| `brand_create_view` | `/fleet/manager/brand/create/` | `GET`, `POST` | `@manager_required` + `fleet.add_carbrand` | `fleet/brand_form.html` یا Redirect | تعریف برند خودروسازی جدید و ثبت لوگوی آن |

### ۵.۳. نماهای اپلیکیشن `rentals` (`rentals/views.py`)

| نام View | مسیر URL | متدها | سطح دسترسی / مجوز | خروجی (Template / Response) | شرح وظیفه |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `create_rental_request_view` | `/rentals/request/<car_id>/` | `POST` (و Redirect در `GET`) | `@login_required` + `rentals.add_rentalcontract` | Redirect به `my_rentals` یا `car_detail.html` | ثبت درخواست رزرو در تراکنش اتمیک با کنترل تداخل، سقف ۳ معلق و ارسال اعلان |
| `my_rentals_view` | `/rentals/my-rentals/` | `GET` | `@login_required` + `rentals.view_rentalcontract` | `rentals/my_rentals.html` | نمایش صفحه‌بندی‌شده قراردادها و آمار درخواست‌های مشتری |
| `cancel_rental_request_view` | `/rentals/cancel/<pk>/` | `POST` | `@login_required` + `rentals.change_rentalcontract` + مالکیت | Redirect به `my_rentals` | لغو قرارداد معلق/آینده پیش از `start_date`، همگام‌سازی وضعیت خودرو و ارسال اعلان |
| `manager_contracts_list_view` | `/rentals/manager/` | `GET` | `@manager_required` + `rentals.can_review_rental` | `rentals/manager_contracts_list.html` | فهرست صفحه‌بندی‌شده کلیه قراردادها با فیلتر بر اساس وضعیت و آمار تجمیعی |
| `manager_contract_review_view` | `/rentals/manager/<pk>/review/` | `GET`, `POST` | `@manager_required` + `rentals.can_review_rental` | `rentals/manager_contract_review.html` یا Redirect | بررسی جزئیات قرارداد، تایید یا رد اتمیک با کنترل Race Condition و ارسال اعلان نتیجه |
| `complete_rental_view` | `/rentals/manager/<pk>/complete/` | `POST` | `@manager_required` + `rentals.can_complete_rental` | Redirect به `manager_contracts_list` | ثبت بازگشت خودرو، تعیین سلامت یا نیاز به تعمیرگاه، بستن قرارداد (`COMPLETED`) و ارسال اعلان |
| `check_availability_api` | `/rentals/api/check-availability/` | `GET` | عمومی | `JsonResponse` | API لحظه‌ای AJAX جهت بررسی آزاد بودن خودرو در بازه زمانی و محاسبه دقیق مبلغ کل |

### ۵.۴. نماهای اپلیکیشن `core` (`core/views.py`)

| نام View | مسیر URL | متدها | سطح دسترسی / مجوز | خروجی (Template / Response) | شرح وظیفه |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `home_view` | `/` | `GET` | عمومی | `core/home.html` | صفحه اصلی شامل فرم جستجوی سریع، شاخص‌های آماری، خودروهای منتخب، برندها و بازدیدهای اخیر |
| `accept_cookies_view` | `/cookies/accept/` | `POST` | عمومی | Redirect امن به صفحه مبدأ | ثبت کوکی `cookie_consent=accepted` برای بستن بنر اطلاعیه کوکی‌ها |
| `custom_403_view` | `handler403` | `GET`/`POST` | کنترلر سراسری خطا | `403.html` (وضعیت ۴۰۳) | نمایش صفحه فارسی عدم دسترسی مجاز و ثبت رویداد امنیتی در `car_rental.security` |
| `custom_404_view` | `handler404` | `GET` | کنترلر سراسری خطا | `404.html` (وضعیت ۴۰۴) | نمایش صفحه فارسی خطای ۴۰۴ منطبق با سیستم طراحی سامانه |

---

## ۶. گزارش تکمیلی پیاده‌سازی فاز ۳، فاز ۴، بخش‌های امتیازی و نتایج تست‌ها

### ۶.۱. خلاصه قابلیت‌های امنیتی و مهندسی فاز ۳ و ۴
- **مدیریت نشست (Session) و کوکی‌ها:** نگهداری امن `last_search` و `recently_viewed_cars` در نشست، پشتیبانی از `remember_me`، ذخیره ترجیحات نمایش (`car_view_mode`)، مرتب‌سازی (`car_sort_by`) و رضایت کوکی (`cookie_consent`) با پرچم‌های `HttpOnly` و `SameSite='Lax'` (و فعال‌سازی خودکار `SECURE_SSL_REDIRECT`، `SESSION_COOKIE_SECURE` و `CSRF_COOKIE_SECURE` در حالت تولید `DEBUG=False`).
- **سیستم لاگینگ چندکاناله:** پیکربندی UTF-8 سازگار با ویندوز در سه فایل `logs/app.log`، `logs/errors.log` و `logs/security.log` به همراه میدل‌ویر `RequestLoggingMiddleware` و سیگنال `user_login_failed`.
- **تأیید ایمیل و پیامک OTP:** ارسال خودکار ایمیل تأیید هنگام ثبت‌نام، باطل‌سازی توکن‌های قبلی، محدودیت ارسال مجدد ۶۰ ثانیه‌ای، کد ۶ رقمی OTP پیامکی با نرمال‌سازی ارقام فارسی و قفل شدن پس از ۵ تلاش اشتباه، به همراه بنر «حالت تست محلی» در `DEBUG=True`.
- **مجوزهای واقعی جنگو (Groups & Permissions):** همگام‌سازی خودکار گروه‌های `Managers` و `Customers`، مجوزهای استاندارد و دامنه (`can_manage_fleet`, `can_review_rental`, `can_complete_rental`) و حفاظت نماها با `PermissionRequiredMixin` و `@permission_required(..., raise_exception=True)`.
- **بهینه‌سازی قالب‌ها (DRY) و ممیزی پنل ادمین:** استخراج اجزای مشترک در `templates/partials/` (`_navbar.html`, `_footer.html`, `_messages.html`, `_status_badge.html`, `_car_card.html`, `_car_grid_results.html`, `_pagination.html`)، افزودن `loading="lazy"` به تصاویر، جلوگیری از تغییر مستقیم وضعیت در `list_editable` ادمین جنگو، و تزریق غیرمخرب داده‌های نمونه (`seed_data`).

### ۶.۲. قابلیت‌های امتیازی (Bonus Features) پیاده‌سازی‌شده
1. **تأیید دوکاناله موبایل با کد پیامکی (SMS OTP)** به همراه محدودیت ۵ تلاش ناموفق و نرمال‌سازی ارقام فارسی/عربی.
2. **اعلان‌های خودکار ایمیل و پیامک در تمام مراحل قرارداد** (`PENDING`، `APPROVED`، `REJECTED`، `CANCELLED`، `COMPLETED`) با ثبت کامل در `NotificationLog`.
3. **کنترل دسترسی مبتنی بر نقش و مجوزهای جنگو (RBAC)** همراه با صفحات اختصاصی `403.html` و `404.html`.
4. **صفحه‌بندی کامل (Pagination)** با حفظ تمام پارامترهای فیلتر در ناوگان و لیست قراردادها.
5. **فیلتر محدوده قیمت (`min_price` و `max_price`)** با اسلایدر تعاملی و فرمت تومان.
6. **دو قابلیت عملی AJAX / Fetch API:** فیلتر/مرتب‌سازی/صفحه‌بندی زنده در صفحه ناوگان + بررسی لحظه‌ای آزاد بودن خودرو و محاسبه نرخ کل در صفحه جزئیات خودرو.
7. **نقشه تعاملی موقعیت تحویل خودرو (Leaflet.js + OpenStreetMap)** در صفحه جزئیات خودرو (نمایش پاپ‌آپ RTL) و فرم مدیر (انتخاب مختصات با کلیک و کشیدن نشانگر).
8. **داشبوردهای اختصاصی مشتری و مدیر** با کارت‌های KPI، نمودارهای تعاملی Chart.js و جدول ممیزی اعلان‌ها.

### ۶.۳. نتایج تست‌های خودکار و بررسی‌های یکپارچگی
- دستور `python manage.py check`: بدون خطا (`0 silenced issues`).
- دستور `python manage.py makemigrations --check --dry-run`: بدون مایگریشن معلق (`No changes detected`).
- اجرای مجموعه کامل تست‌های خودکار (`python manage.py test`) پس از آخرین ویرایش در ۴ اپلیکیشن (`accounts`، `fleet`، `rentals`، `core`):
  - **تعداد کل تست‌های اجراشده:** **۵۹ تست خودکار (Unit & Integration Tests)**
  - **نتیجه:** **۵۹ تست موفق (`OK`) — ۰ خطا، ۰ شکست و ۰ تست ردشده.**
