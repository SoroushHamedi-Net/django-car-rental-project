--
-- PostgreSQL database dump
--

\restrict mdDpMG2ayZCLwIn4KeQwZAm6nG4QF5XGefU3oUeAoxrjCmAb8t45BGRX6t7amUe

-- Dumped from database version 18.6
-- Dumped by pg_dump version 18.6

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

ALTER TABLE IF EXISTS ONLY public.rentals_rentalcontract DROP CONSTRAINT IF EXISTS rentals_rentalcontract_car_id_1d2fb251_fk_fleet_car_id;
ALTER TABLE IF EXISTS ONLY public.rentals_rentalcontract DROP CONSTRAINT IF EXISTS rentals_rentalcontra_reviewed_by_id_aeb9db3c_fk_accounts_;
ALTER TABLE IF EXISTS ONLY public.rentals_rentalcontract DROP CONSTRAINT IF EXISTS rentals_rentalcontra_customer_id_0492dd65_fk_accounts_;
ALTER TABLE IF EXISTS ONLY public.fleet_car DROP CONSTRAINT IF EXISTS fleet_car_created_by_id_c31cb548_fk_accounts_customuser_id;
ALTER TABLE IF EXISTS ONLY public.fleet_car DROP CONSTRAINT IF EXISTS fleet_car_brand_id_fcb2053d_fk_fleet_carbrand_id;
ALTER TABLE IF EXISTS ONLY public.django_admin_log DROP CONSTRAINT IF EXISTS django_admin_log_user_id_c564eba6_fk_accounts_customuser_id;
ALTER TABLE IF EXISTS ONLY public.django_admin_log DROP CONSTRAINT IF EXISTS django_admin_log_content_type_id_c4bce8eb_fk_django_co;
ALTER TABLE IF EXISTS ONLY public.core_notificationlog DROP CONSTRAINT IF EXISTS core_notificationlog_recipient_id_708a156e_fk_accounts_;
ALTER TABLE IF EXISTS ONLY public.auth_permission DROP CONSTRAINT IF EXISTS auth_permission_content_type_id_2f476e4b_fk_django_co;
ALTER TABLE IF EXISTS ONLY public.auth_group_permissions DROP CONSTRAINT IF EXISTS auth_group_permissions_group_id_b120cbf9_fk_auth_group_id;
ALTER TABLE IF EXISTS ONLY public.auth_group_permissions DROP CONSTRAINT IF EXISTS auth_group_permissio_permission_id_84c5c92e_fk_auth_perm;
ALTER TABLE IF EXISTS ONLY public.accounts_verificationtoken DROP CONSTRAINT IF EXISTS accounts_verificatio_user_id_5e23d165_fk_accounts_;
ALTER TABLE IF EXISTS ONLY public.accounts_customuser_groups DROP CONSTRAINT IF EXISTS accounts_customuser_groups_group_id_86ba5f9e_fk_auth_group_id;
ALTER TABLE IF EXISTS ONLY public.accounts_customuser_user_permissions DROP CONSTRAINT IF EXISTS accounts_customuser__permission_id_aea3d0e5_fk_auth_perm;
ALTER TABLE IF EXISTS ONLY public.accounts_customuser_groups DROP CONSTRAINT IF EXISTS accounts_customuser__customuser_id_bc55088e_fk_accounts_;
ALTER TABLE IF EXISTS ONLY public.accounts_customuser_user_permissions DROP CONSTRAINT IF EXISTS accounts_customuser__customuser_id_0deaefae_fk_accounts_;
DROP INDEX IF EXISTS public.rentals_rentalcontract_reviewed_by_id_aeb9db3c;
DROP INDEX IF EXISTS public.rentals_rentalcontract_customer_id_0492dd65;
DROP INDEX IF EXISTS public.rentals_rentalcontract_contract_code_05dff93d_like;
DROP INDEX IF EXISTS public.rentals_rentalcontract_car_id_1d2fb251;
DROP INDEX IF EXISTS public.rental_overlap_idx;
DROP INDEX IF EXISTS public.fleet_carbrand_name_1e311965_like;
DROP INDEX IF EXISTS public.fleet_car_created_by_id_c31cb548;
DROP INDEX IF EXISTS public.fleet_car_brand_id_fcb2053d;
DROP INDEX IF EXISTS public.django_session_session_key_c0390e0f_like;
DROP INDEX IF EXISTS public.django_session_expire_date_a5c62663;
DROP INDEX IF EXISTS public.django_admin_log_user_id_c564eba6;
DROP INDEX IF EXISTS public.django_admin_log_content_type_id_c4bce8eb;
DROP INDEX IF EXISTS public.core_notificationlog_recipient_id_708a156e;
DROP INDEX IF EXISTS public.auth_permission_content_type_id_2f476e4b;
DROP INDEX IF EXISTS public.auth_group_permissions_permission_id_84c5c92e;
DROP INDEX IF EXISTS public.auth_group_permissions_group_id_b120cbf9;
DROP INDEX IF EXISTS public.auth_group_name_a6ea08ec_like;
DROP INDEX IF EXISTS public.accounts_verificationtoken_user_id_5e23d165;
DROP INDEX IF EXISTS public.accounts_customuser_username_722f3555_like;
DROP INDEX IF EXISTS public.accounts_customuser_user_permissions_permission_id_aea3d0e5;
DROP INDEX IF EXISTS public.accounts_customuser_user_permissions_customuser_id_0deaefae;
DROP INDEX IF EXISTS public.accounts_customuser_phone_number_32c4e511_like;
DROP INDEX IF EXISTS public.accounts_customuser_groups_group_id_86ba5f9e;
DROP INDEX IF EXISTS public.accounts_customuser_groups_customuser_id_bc55088e;
ALTER TABLE IF EXISTS ONLY public.rentals_rentalcontract DROP CONSTRAINT IF EXISTS rentals_rentalcontract_pkey;
ALTER TABLE IF EXISTS ONLY public.rentals_rentalcontract DROP CONSTRAINT IF EXISTS rentals_rentalcontract_contract_code_key;
ALTER TABLE IF EXISTS ONLY public.fleet_carbrand DROP CONSTRAINT IF EXISTS fleet_carbrand_pkey;
ALTER TABLE IF EXISTS ONLY public.fleet_carbrand DROP CONSTRAINT IF EXISTS fleet_carbrand_name_key;
ALTER TABLE IF EXISTS ONLY public.fleet_car DROP CONSTRAINT IF EXISTS fleet_car_pkey;
ALTER TABLE IF EXISTS ONLY public.django_session DROP CONSTRAINT IF EXISTS django_session_pkey;
ALTER TABLE IF EXISTS ONLY public.django_migrations DROP CONSTRAINT IF EXISTS django_migrations_pkey;
ALTER TABLE IF EXISTS ONLY public.django_content_type DROP CONSTRAINT IF EXISTS django_content_type_pkey;
ALTER TABLE IF EXISTS ONLY public.django_content_type DROP CONSTRAINT IF EXISTS django_content_type_app_label_model_76bd3d3b_uniq;
ALTER TABLE IF EXISTS ONLY public.django_admin_log DROP CONSTRAINT IF EXISTS django_admin_log_pkey;
ALTER TABLE IF EXISTS ONLY public.core_notificationlog DROP CONSTRAINT IF EXISTS core_notificationlog_pkey;
ALTER TABLE IF EXISTS ONLY public.auth_permission DROP CONSTRAINT IF EXISTS auth_permission_pkey;
ALTER TABLE IF EXISTS ONLY public.auth_permission DROP CONSTRAINT IF EXISTS auth_permission_content_type_id_codename_01ab375a_uniq;
ALTER TABLE IF EXISTS ONLY public.auth_group DROP CONSTRAINT IF EXISTS auth_group_pkey;
ALTER TABLE IF EXISTS ONLY public.auth_group_permissions DROP CONSTRAINT IF EXISTS auth_group_permissions_pkey;
ALTER TABLE IF EXISTS ONLY public.auth_group_permissions DROP CONSTRAINT IF EXISTS auth_group_permissions_group_id_permission_id_0cd325b0_uniq;
ALTER TABLE IF EXISTS ONLY public.auth_group DROP CONSTRAINT IF EXISTS auth_group_name_key;
ALTER TABLE IF EXISTS ONLY public.accounts_verificationtoken DROP CONSTRAINT IF EXISTS accounts_verificationtoken_pkey;
ALTER TABLE IF EXISTS ONLY public.accounts_customuser DROP CONSTRAINT IF EXISTS accounts_customuser_username_key;
ALTER TABLE IF EXISTS ONLY public.accounts_customuser_user_permissions DROP CONSTRAINT IF EXISTS accounts_customuser_user_permissions_pkey;
ALTER TABLE IF EXISTS ONLY public.accounts_customuser_user_permissions DROP CONSTRAINT IF EXISTS accounts_customuser_user_customuser_id_permission_9632a709_uniq;
ALTER TABLE IF EXISTS ONLY public.accounts_customuser DROP CONSTRAINT IF EXISTS accounts_customuser_pkey;
ALTER TABLE IF EXISTS ONLY public.accounts_customuser DROP CONSTRAINT IF EXISTS accounts_customuser_phone_number_key;
ALTER TABLE IF EXISTS ONLY public.accounts_customuser_groups DROP CONSTRAINT IF EXISTS accounts_customuser_groups_pkey;
ALTER TABLE IF EXISTS ONLY public.accounts_customuser_groups DROP CONSTRAINT IF EXISTS accounts_customuser_groups_customuser_id_group_id_c074bdcb_uniq;
DROP TABLE IF EXISTS public.rentals_rentalcontract;
DROP TABLE IF EXISTS public.fleet_carbrand;
DROP TABLE IF EXISTS public.fleet_car;
DROP TABLE IF EXISTS public.django_session;
DROP TABLE IF EXISTS public.django_migrations;
DROP TABLE IF EXISTS public.django_content_type;
DROP TABLE IF EXISTS public.django_admin_log;
DROP TABLE IF EXISTS public.core_notificationlog;
DROP TABLE IF EXISTS public.auth_permission;
DROP TABLE IF EXISTS public.auth_group_permissions;
DROP TABLE IF EXISTS public.auth_group;
DROP TABLE IF EXISTS public.accounts_verificationtoken;
DROP TABLE IF EXISTS public.accounts_customuser_user_permissions;
DROP TABLE IF EXISTS public.accounts_customuser_groups;
DROP TABLE IF EXISTS public.accounts_customuser;
SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: accounts_customuser; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.accounts_customuser (
    id bigint NOT NULL,
    password character varying(128) NOT NULL,
    last_login timestamp with time zone,
    is_superuser boolean NOT NULL,
    username character varying(150) NOT NULL,
    first_name character varying(150) NOT NULL,
    last_name character varying(150) NOT NULL,
    email character varying(254) NOT NULL,
    is_staff boolean NOT NULL,
    is_active boolean NOT NULL,
    date_joined timestamp with time zone NOT NULL,
    role character varying(20) NOT NULL,
    phone_number character varying(15) NOT NULL,
    national_code character varying(10),
    is_email_verified boolean NOT NULL,
    is_phone_verified boolean NOT NULL
);


--
-- Name: accounts_customuser_groups; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.accounts_customuser_groups (
    id bigint NOT NULL,
    customuser_id bigint NOT NULL,
    group_id integer NOT NULL
);


--
-- Name: accounts_customuser_groups_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.accounts_customuser_groups ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.accounts_customuser_groups_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: accounts_customuser_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.accounts_customuser ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.accounts_customuser_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: accounts_customuser_user_permissions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.accounts_customuser_user_permissions (
    id bigint NOT NULL,
    customuser_id bigint NOT NULL,
    permission_id integer NOT NULL
);


--
-- Name: accounts_customuser_user_permissions_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.accounts_customuser_user_permissions ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.accounts_customuser_user_permissions_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: accounts_verificationtoken; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.accounts_verificationtoken (
    id bigint NOT NULL,
    token character varying(64) NOT NULL,
    token_type character varying(10) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    is_used boolean NOT NULL,
    user_id bigint NOT NULL,
    failed_attempts smallint NOT NULL,
    CONSTRAINT accounts_verificationtoken_failed_attempts_check CHECK ((failed_attempts >= 0))
);


--
-- Name: accounts_verificationtoken_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.accounts_verificationtoken ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.accounts_verificationtoken_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: auth_group; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.auth_group (
    id integer NOT NULL,
    name character varying(150) NOT NULL
);


--
-- Name: auth_group_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.auth_group ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.auth_group_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: auth_group_permissions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.auth_group_permissions (
    id bigint NOT NULL,
    group_id integer NOT NULL,
    permission_id integer NOT NULL
);


--
-- Name: auth_group_permissions_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.auth_group_permissions ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.auth_group_permissions_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: auth_permission; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.auth_permission (
    id integer NOT NULL,
    name character varying(255) NOT NULL,
    content_type_id integer NOT NULL,
    codename character varying(100) NOT NULL
);


--
-- Name: auth_permission_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.auth_permission ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.auth_permission_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: core_notificationlog; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.core_notificationlog (
    id bigint NOT NULL,
    channel character varying(10) NOT NULL,
    subject character varying(200) NOT NULL,
    message text NOT NULL,
    is_sent boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    recipient_id bigint NOT NULL
);


--
-- Name: core_notificationlog_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.core_notificationlog ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.core_notificationlog_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: django_admin_log; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.django_admin_log (
    id integer NOT NULL,
    action_time timestamp with time zone NOT NULL,
    object_id text,
    object_repr character varying(200) NOT NULL,
    action_flag smallint NOT NULL,
    change_message text NOT NULL,
    content_type_id integer,
    user_id bigint NOT NULL,
    CONSTRAINT django_admin_log_action_flag_check CHECK ((action_flag >= 0))
);


--
-- Name: django_admin_log_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.django_admin_log ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.django_admin_log_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: django_content_type; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.django_content_type (
    id integer NOT NULL,
    app_label character varying(100) NOT NULL,
    model character varying(100) NOT NULL
);


--
-- Name: django_content_type_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.django_content_type ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.django_content_type_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: django_migrations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.django_migrations (
    id bigint NOT NULL,
    app character varying(255) NOT NULL,
    name character varying(255) NOT NULL,
    applied timestamp with time zone NOT NULL
);


--
-- Name: django_migrations_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.django_migrations ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.django_migrations_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: django_session; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.django_session (
    session_key character varying(40) NOT NULL,
    session_data text NOT NULL,
    expire_date timestamp with time zone NOT NULL
);


--
-- Name: fleet_car; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fleet_car (
    id bigint NOT NULL,
    model_name character varying(100) NOT NULL,
    year integer NOT NULL,
    daily_price numeric(12,0) NOT NULL,
    capacity smallint NOT NULL,
    features text NOT NULL,
    status character varying(20) NOT NULL,
    pickup_address character varying(255) NOT NULL,
    latitude double precision NOT NULL,
    longitude double precision NOT NULL,
    image character varying(100),
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    created_by_id bigint,
    brand_id bigint NOT NULL,
    CONSTRAINT fleet_car_capacity_check CHECK ((capacity >= 0)),
    CONSTRAINT fleet_car_year_check CHECK ((year >= 0))
);


--
-- Name: fleet_car_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.fleet_car ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.fleet_car_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: fleet_carbrand; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fleet_carbrand (
    id bigint NOT NULL,
    name character varying(100) NOT NULL,
    country character varying(100) NOT NULL,
    logo character varying(100),
    created_at timestamp with time zone NOT NULL
);


--
-- Name: fleet_carbrand_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.fleet_carbrand ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.fleet_carbrand_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: rentals_rentalcontract; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.rentals_rentalcontract (
    id bigint NOT NULL,
    contract_code character varying(24) NOT NULL,
    start_date date NOT NULL,
    end_date date NOT NULL,
    daily_rate_snapshot numeric(12,0) NOT NULL,
    total_price numeric(14,0) NOT NULL,
    status character varying(20) NOT NULL,
    manager_note text NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    car_id bigint NOT NULL,
    customer_id bigint NOT NULL,
    reviewed_by_id bigint
);


--
-- Name: rentals_rentalcontract_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.rentals_rentalcontract ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.rentals_rentalcontract_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Data for Name: accounts_customuser; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.accounts_customuser (id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined, role, phone_number, national_code, is_email_verified, is_phone_verified) FROM stdin;
1	!pfia0gU5melM8keZOouUaprmwNxiJ1GW9w5h0Imc	2026-12-01 20:09:21.135067+03:30	t	manager1	سروش	حامدی	manager1@example.com	t	t	2026-11-09 23:54:21.181524+03:30	MANAGER	09121111111	0011223344	t	t
2	!YWQmJ2SL52k7qUxG6essVTZJf52wOSYD06Jrmqol	2026-12-02 10:48:08.352645+03:30	f	manager2	نورا	نوراسفرد	manager2@example.com	t	t	2026-11-09 23:54:21.386389+03:30	MANAGER	09122222222	0022334455	t	t
3	!Y1pXL4Fzp1sXt08W2yOGM76c8rW1q8KrqlEc6t1j	2026-12-02 10:48:54.785623+03:30	f	customer1	علی	محمدی	ali@example.com	f	t	2026-11-09 23:54:21.548913+03:30	CUSTOMER	09123333333	0033445566	t	f
4	!dexSSoFnX85ul8Eso4AQt4TIJoET0oGfTnXFtkRy	\N	f	customer2	سارا	کریمی	sara@example.com	f	t	2026-11-09 23:54:21.70149+03:30	CUSTOMER	09124444444	0044556677	t	f
5	!W8EWV9r8c4DnN0b4SOd1KHN5m2zeQrCC0xkbsA68	\N	f	customer3	رضا	صادقی	reza@example.com	f	t	2026-11-09 23:54:21.854576+03:30	CUSTOMER	09125555555	0055667788	t	f
6	!Sptwd31yIP3iux5T8dEDrH6AKPlBgeTVxRvrL1O8	2026-12-01 12:16:35.091851+03:30	f	customer4	مریم	احمدی	maryam@example.com	f	t	2026-11-09 23:54:22.017945+03:30	CUSTOMER	09126666666	0066778899	t	f
7	!G2PTnGzqSLZntquK5tXULfxFduc2JUdwZkkgdpQM	2026-12-01 15:19:09.684853+03:30	f	customer5	?????	????	customer5@example.com	f	t	2026-12-01 15:19:08.975652+03:30	CUSTOMER	09127777777	0077889900	f	f
\.


--
-- Data for Name: accounts_customuser_groups; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.accounts_customuser_groups (id, customuser_id, group_id) FROM stdin;
1	7	2
2	6	2
3	5	2
4	4	2
5	3	2
6	2	1
7	1	1
\.


--
-- Data for Name: accounts_customuser_user_permissions; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.accounts_customuser_user_permissions (id, customuser_id, permission_id) FROM stdin;
\.


--
-- Data for Name: accounts_verificationtoken; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.accounts_verificationtoken (id, token, token_type, created_at, expires_at, is_used, user_id, failed_attempts) FROM stdin;
\.


--
-- Data for Name: auth_group; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.auth_group (id, name) FROM stdin;
1	Managers
2	Customers
\.


--
-- Data for Name: auth_group_permissions; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.auth_group_permissions (id, group_id, permission_id) FROM stdin;
1	2	32
2	2	36
3	2	37
4	2	38
5	2	40
6	1	32
7	1	33
8	1	34
9	1	35
10	1	36
11	1	37
12	1	38
13	1	40
14	1	44
15	1	29
16	1	30
17	1	45
18	1	46
19	1	47
\.


--
-- Data for Name: auth_permission; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.auth_permission (id, name, content_type_id, codename) FROM stdin;
1	Can add log entry	1	add_logentry
2	Can change log entry	1	change_logentry
3	Can delete log entry	1	delete_logentry
4	Can view log entry	1	view_logentry
5	Can add permission	2	add_permission
6	Can change permission	2	change_permission
7	Can delete permission	2	delete_permission
8	Can view permission	2	view_permission
9	Can add group	3	add_group
10	Can change group	3	change_group
11	Can delete group	3	delete_group
12	Can view group	3	view_group
13	Can add content type	4	add_contenttype
14	Can change content type	4	change_contenttype
15	Can delete content type	4	delete_contenttype
16	Can view content type	4	view_contenttype
17	Can add session	5	add_session
18	Can change session	5	change_session
19	Can delete session	5	delete_session
20	Can view session	5	view_session
21	Can add کاربر	6	add_customuser
22	Can change کاربر	6	change_customuser
23	Can delete کاربر	6	delete_customuser
24	Can view کاربر	6	view_customuser
25	Can add توکن اعتبارسنجی	7	add_verificationtoken
26	Can change توکن اعتبارسنجی	7	change_verificationtoken
27	Can delete توکن اعتبارسنجی	7	delete_verificationtoken
28	Can view توکن اعتبارسنجی	7	view_verificationtoken
29	Can add برند خودرو	8	add_carbrand
30	Can change برند خودرو	8	change_carbrand
31	Can delete برند خودرو	8	delete_carbrand
32	Can view برند خودرو	8	view_carbrand
33	Can add خودرو	9	add_car
34	Can change خودرو	9	change_car
35	Can delete خودرو	9	delete_car
36	Can view خودرو	9	view_car
37	Can add قرارداد اجاره	10	add_rentalcontract
38	Can change قرارداد اجاره	10	change_rentalcontract
39	Can delete قرارداد اجاره	10	delete_rentalcontract
40	Can view قرارداد اجاره	10	view_rentalcontract
41	Can add گزارش اعلان	11	add_notificationlog
42	Can change گزارش اعلان	11	change_notificationlog
43	Can delete گزارش اعلان	11	delete_notificationlog
44	Can view گزارش اعلان	11	view_notificationlog
45	امکان مدیریت کامل ناوگان خودرو	9	can_manage_fleet
46	امکان بررسی، تأیید یا رد قراردادهای اجاره	10	can_review_rental
47	امکان ثبت بازگشت خودرو و اتمام قرارداد	10	can_complete_rental
\.


--
-- Data for Name: core_notificationlog; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.core_notificationlog (id, channel, subject, message, is_sent, created_at, recipient_id) FROM stdin;
1	EMAIL	تأیید قرارداد اجاره خودرو	قرارداد اجاره خودرو مرسدس بنز E250 با موفقیت تأیید و آماده تحویل در نیاوران است.	t	2026-12-14 02:52:03.916156+03:30	3
2	SMS	کد تأیید شماره همراه (OTP)	کد تأیید شش‌رقمی شما در سامانه اجاره خودرو با موفقیت تأیید گردید.	t	2026-12-14 02:52:03.918416+03:30	3
\.


--
-- Data for Name: django_admin_log; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.django_admin_log (id, action_time, object_id, object_repr, action_flag, change_message, content_type_id, user_id) FROM stdin;
\.


--
-- Data for Name: django_content_type; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.django_content_type (id, app_label, model) FROM stdin;
1	admin	logentry
2	auth	permission
3	auth	group
4	contenttypes	contenttype
5	sessions	session
6	accounts	customuser
7	accounts	verificationtoken
8	fleet	carbrand
9	fleet	car
10	rentals	rentalcontract
11	core	notificationlog
\.


--
-- Data for Name: django_migrations; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.django_migrations (id, app, name, applied) FROM stdin;
1	contenttypes	0001_initial	2026-11-01 21:27:58.128973+03:30
2	contenttypes	0002_remove_content_type_name	2026-11-01 21:27:58.133313+03:30
3	auth	0001_initial	2026-11-01 21:27:58.153704+03:30
4	auth	0002_alter_permission_name_max_length	2026-11-01 21:27:58.156387+03:30
5	auth	0003_alter_user_email_max_length	2026-11-01 21:27:58.15872+03:30
6	auth	0004_alter_user_username_opts	2026-11-01 21:27:58.161278+03:30
7	auth	0005_alter_user_last_login_null	2026-11-01 21:27:58.163525+03:30
8	auth	0006_require_contenttypes_0002	2026-11-01 21:27:58.164034+03:30
9	auth	0007_alter_validators_add_error_messages	2026-11-01 21:27:58.166281+03:30
10	auth	0008_alter_user_username_max_length	2026-11-01 21:27:58.168815+03:30
11	auth	0009_alter_user_last_name_max_length	2026-11-01 21:27:58.171083+03:30
12	auth	0010_alter_group_name_max_length	2026-11-01 21:27:58.174064+03:30
13	auth	0011_update_proxy_permissions	2026-11-01 21:27:58.176468+03:30
14	auth	0012_alter_user_first_name_max_length	2026-11-01 21:27:58.17896+03:30
15	accounts	0001_initial	2026-11-01 21:27:58.21079+03:30
16	admin	0001_initial	2026-11-01 21:27:58.222783+03:30
17	admin	0002_logentry_remove_auto_add	2026-11-01 21:27:58.227141+03:30
18	admin	0003_logentry_add_action_flag_choices	2026-11-01 21:27:58.23115+03:30
19	core	0001_initial	2026-11-01 21:27:58.239756+03:30
20	fleet	0001_initial	2026-11-01 21:27:58.256338+03:30
21	rentals	0001_initial	2026-11-01 21:27:58.274603+03:30
22	sessions	0001_initial	2026-11-01 21:27:58.279077+03:30
23	fleet	0002_alter_car_brand_alter_car_image_alter_car_year_and_more	2026-12-01 20:00:30.342909+03:30
24	rentals	0002_alter_rentalcontract_car_and_more	2026-12-01 20:00:30.418345+03:30
25	accounts	0002_alter_customuser_managers	2026-12-06 16:23:55.745015+03:30
26	accounts	0003_verificationtoken_failed_attempts	2026-12-14 02:46:51.270106+03:30
27	fleet	0003_alter_car_options	2026-12-14 02:48:11.869283+03:30
28	rentals	0003_alter_rentalcontract_options	2026-12-14 02:48:11.877001+03:30
\.


--
-- Data for Name: django_session; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.django_session (session_key, session_data, expire_date) FROM stdin;
\.


--
-- Data for Name: fleet_car; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.fleet_car (id, model_name, year, daily_price, capacity, features, status, pickup_address, latitude, longitude, image, created_at, updated_at, created_by_id, brand_id) FROM stdin;
1	C200	2020	9500000	5	کیت AMG، رادار نقطه کور، صندلی چرم طبیعی، سیستم صوتی برمستر، بیمه بدنه کامل	AVAILABLE	تهران، سعادت‌آباد، خیابان سرو غربی	35.7765	51.3688		2026-11-09 23:54:22.202404+03:30	2026-11-09 23:54:22.202421+03:30	1	1
2	E250	2021	14000000	5	سقف پانوراما، اتوپارک، دوربین ۳۶۰ درجه، کروز کنترل هوشمند، پکیج اختصاصی VIP	RENTED	تهران، نیاوران، سه راه یاسر	35.8152	51.4678		2026-11-09 23:54:22.209582+03:30	2026-11-09 23:54:22.209601+03:30	1	1
3	Camry	2018	4800000	5	هیبرید، مصرف سوخت فوق‌العاده کم، سواری نرم و راحت، سیستم صوتی JBL	AVAILABLE	تهران، میدان ونک، خیابان گاندی	35.7575	51.4116		2026-11-09 23:54:22.21153+03:30	2026-11-09 23:54:22.211538+03:30	1	2
4	RAV4	2019	6500000	5	دو دیفرانسیل AWD، گرمکن صندلی‌ها، سیستم کنترل کشش در سراشیبی، مانیتور لمسی بزرگ	AVAILABLE	تهران، شهرک غرب، بلوار دادمان	35.7612	51.3789		2026-11-09 23:54:22.213016+03:30	2026-11-09 23:54:22.213022+03:30	1	2
5	Sonata LF	2017	3900000	5	فول کامل، درایو مود، ترمز دستی برقی، اتوهلد، پرده عقب برقی	AVAILABLE	تهران، صادقیه، بلوار فردوس شرق	35.7208	51.3142		2026-11-09 23:54:22.214338+03:30	2026-11-09 23:54:22.214344+03:30	1	3
6	Santa Fe	2018	5800000	7	۷ نفره خانوادگی، دو دیفرانسیل، صندوق برقی، چک فنی دوره‌ای و سرویس لنت و تعویض روغن	MAINTENANCE	تهران، میدان آزادی، تعمیرگاه مرکزی سامانه	35.6997	51.3541		2026-11-09 23:54:22.215556+03:30	2026-11-09 23:54:22.215561+03:30	1	3
7	Sportage	2017	4500000	5	سقف شیشه‌ای پانوراما، تهویه دوگانه اتوماتیک، شیب‌سنج، رینگ ۱۸ اینچی اسپرت	AVAILABLE	تهران، میدان آرژانتین، خیابان وزرا	35.739	51.416		2026-11-09 23:54:22.217618+03:30	2026-11-09 23:54:22.217635+03:30	1	4
8	Cerato	2016	2600000	5	موتور ۲۰۰۰ سی‌سی، پدال شیفتر پشت فرمان، کی‌لس استارت، بیمه شخص ثالث و بدنه کامل	RENTED	تهران، پاسداران، گلستان پنجم	35.7711	51.4645		2026-11-09 23:54:22.218981+03:30	2026-11-09 23:54:22.218987+03:30	1	4
9	206 SD	1399	950000	4	صندوق‌دار V8، بسیار تمیز و کم‌مصرف، مناسب سفرهای شهری و اقتصادی، کولر و بخاری عالی	AVAILABLE	تهران، میدان هفت تیر، خیابان مفتح شمالی	35.7225	51.4284		2026-11-09 23:54:22.220214+03:30	2026-11-09 23:54:22.22022+03:30	1	5
10	207i MC	1401	1350000	4	سقف قرمز دو رنگ، مانیتور مالتی مدیا، کروز کنترل، فرمان برقی، رینگ آلومینیومی	AVAILABLE	تهران، پیروزی، خیابان نبرد شمالی	35.6881	51.4795		2026-11-09 23:54:22.221437+03:30	2026-11-09 23:54:22.221442+03:30	1	5
11	Maybach	2026	10000000	4		AVAILABLE	تهران، میدان آزادی، دفتر مرکزی سامانه	35.6892	51.389		2026-11-24 13:54:35.101361+03:30	2026-11-24 13:54:35.101373+03:30	1	1
12	206 SD	2020	950000	4	صندوق‌دار V8، بسیار تمیز و کم‌مصرف، مناسب سفرهای شهری و اقتصادی، کولر و بخاری عالی	AVAILABLE	تهران، میدان هفت تیر، خیابان مفتح شمالی	35.7225	51.4284		2026-12-14 02:52:03.833268+03:30	2026-12-14 02:52:03.833287+03:30	1	5
13	207i MC	2022	1350000	4	سقف قرمز دو رنگ، مانیتور مالتی مدیا، کروز کنترل، فرمان برقی، رینگ آلومینیومی	AVAILABLE	تهران، پیروزی، خیابان نبرد شمالی	35.6881	51.4795		2026-12-14 02:52:03.841473+03:30	2026-12-14 02:52:03.841487+03:30	1	5
\.


--
-- Data for Name: fleet_carbrand; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.fleet_carbrand (id, name, country, logo, created_at) FROM stdin;
1	مرسدس بنز	آلمان		2026-11-09 23:54:22.191042+03:30
2	تویوتا	ژاپن		2026-11-09 23:54:22.193985+03:30
3	هیوندای	کره جنوبی		2026-11-09 23:54:22.195252+03:30
4	کیا	کره جنوبی		2026-11-09 23:54:22.196748+03:30
5	پژو	فرانسه		2026-11-09 23:54:22.197794+03:30
\.


--
-- Data for Name: rentals_rentalcontract; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.rentals_rentalcontract (id, contract_code, start_date, end_date, daily_rate_snapshot, total_price, status, manager_note, created_at, updated_at, car_id, customer_id, reviewed_by_id) FROM stdin;
1	CR-DEAC3DD7	2026-11-07	2026-11-12	14000000	70000000	APPROVED	قرارداد تایید و کلید و مدارک در نیاوران تحویل مشتری گردید.	2026-11-09 23:54:22.249372+03:30	2026-11-09 23:54:22.249381+03:30	2	3	1
2	CR-C4D35044	2026-11-08	2026-11-13	2600000	13000000	APPROVED	مدارک و ودیعه نقدی دریافت شد، خودرو در اجاره می‌باشد.	2026-11-09 23:54:22.252579+03:30	2026-11-09 23:54:22.252587+03:30	8	4	1
3	CR-BA5BB1F8	2026-11-14	2026-11-17	4800000	14400000	PENDING		2026-11-09 23:54:22.254025+03:30	2026-11-09 23:54:22.254032+03:30	3	3	\N
4	CR-D0C06049	2026-11-11	2026-11-15	3900000	15600000	PENDING		2026-11-09 23:54:22.25527+03:30	2026-11-09 23:54:22.255275+03:30	5	5	\N
5	CR-F8B44F6B	2026-10-30	2026-11-03	1350000	5400000	COMPLETED	خودرو بدون هیچ‌گونه خسارت تحویل گرفته و ودیعه مسترد شد.	2026-11-09 23:54:22.256526+03:30	2026-11-09 23:54:22.256532+03:30	10	4	1
6	CR-D8E48E77	2026-11-04	2026-11-06	9500000	19000000	REJECTED	عدم انطباق مدارک بارگذاری شده با هویت متقاضی.	2026-11-09 23:54:22.257633+03:30	2026-11-09 23:54:22.257639+03:30	1	6	1
7	CR-2A457056	2026-11-21	2026-11-26	14000000	70000000	APPROVED	قرارداد تایید و کلید و مدارک در نیاوران تحویل مشتری گردید.	2026-11-23 21:13:34.217008+03:30	2026-11-23 21:13:34.217029+03:30	2	3	1
8	CR-284F01D3	2026-11-22	2026-11-27	2600000	13000000	APPROVED	مدارک و ودیعه نقدی دریافت شد، خودرو در اجاره می‌باشد.	2026-11-23 21:13:34.231137+03:30	2026-11-23 21:13:34.231147+03:30	8	4	1
9	CR-7A264EEE	2026-11-28	2026-12-01	4800000	14400000	PENDING		2026-11-23 21:13:34.234465+03:30	2026-11-23 21:13:34.234477+03:30	3	3	\N
10	CR-C08AD8BE	2026-11-25	2026-11-29	3900000	15600000	PENDING		2026-11-23 21:13:34.236735+03:30	2026-11-23 21:13:34.236744+03:30	5	5	\N
11	CR-11968E00	2026-11-13	2026-11-17	1350000	5400000	COMPLETED	خودرو بدون هیچ‌گونه خسارت تحویل گرفته و ودیعه مسترد شد.	2026-11-23 21:13:34.238456+03:30	2026-11-23 21:13:34.238463+03:30	10	4	1
12	CR-C92D0ED0	2026-11-18	2026-11-20	9500000	19000000	REJECTED	عدم انطباق مدارک بارگذاری شده با هویت متقاضی.	2026-11-23 21:13:34.240074+03:30	2026-11-23 21:13:34.240081+03:30	1	6	1
14	CR-9AF1FBF7	2026-11-25	2026-12-02	10000000	70000000	REJECTED		2026-11-24 19:54:19.10517+03:30	2026-11-24 19:55:24.19717+03:30	11	3	1
15	CR-29182F78	2026-12-12	2026-12-17	14000000	70000000	APPROVED	قرارداد تایید و کلید و مدارک در نیاوران تحویل مشتری گردید.	2026-12-14 02:52:03.880912+03:30	2026-12-14 02:52:03.880928+03:30	2	3	1
16	CR-426CD468	2026-12-13	2026-12-18	2600000	13000000	APPROVED	مدارک و ودیعه نقدی دریافت شد، خودرو در اجاره می‌باشد.	2026-12-14 02:52:03.888491+03:30	2026-12-14 02:52:03.88851+03:30	8	4	1
17	CR-00B2C857	2026-12-19	2026-12-22	4800000	14400000	PENDING		2026-12-14 02:52:03.893632+03:30	2026-12-14 02:52:03.893645+03:30	3	3	\N
18	CR-76E65F76	2026-12-16	2026-12-20	3900000	15600000	PENDING		2026-12-14 02:52:03.898892+03:30	2026-12-14 02:52:03.898905+03:30	5	5	\N
19	CR-D8360335	2026-12-04	2026-12-08	1350000	5400000	COMPLETED	خودرو بدون هیچ‌گونه خسارت تحویل گرفته و ودیعه مسترد شد.	2026-12-14 02:52:03.903507+03:30	2026-12-14 02:52:03.90352+03:30	13	4	1
20	CR-B29DCB14	2026-12-09	2026-12-11	9500000	19000000	REJECTED	عدم انطباق مدارک بارگذاری شده با هویت متقاضی.	2026-12-14 02:52:03.908993+03:30	2026-12-14 02:52:03.909003+03:30	1	6	1
\.


--
-- Name: accounts_customuser_groups_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.accounts_customuser_groups_id_seq', 7, true);


--
-- Name: accounts_customuser_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.accounts_customuser_id_seq', 7, true);


--
-- Name: accounts_customuser_user_permissions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.accounts_customuser_user_permissions_id_seq', 1, false);


--
-- Name: accounts_verificationtoken_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.accounts_verificationtoken_id_seq', 1, false);


--
-- Name: auth_group_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.auth_group_id_seq', 2, true);


--
-- Name: auth_group_permissions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.auth_group_permissions_id_seq', 19, true);


--
-- Name: auth_permission_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.auth_permission_id_seq', 47, true);


--
-- Name: core_notificationlog_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.core_notificationlog_id_seq', 2, true);


--
-- Name: django_admin_log_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.django_admin_log_id_seq', 1, false);


--
-- Name: django_content_type_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.django_content_type_id_seq', 11, true);


--
-- Name: django_migrations_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.django_migrations_id_seq', 28, true);


--
-- Name: fleet_car_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fleet_car_id_seq', 13, true);


--
-- Name: fleet_carbrand_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fleet_carbrand_id_seq', 5, true);


--
-- Name: rentals_rentalcontract_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.rentals_rentalcontract_id_seq', 20, true);


--
-- Name: accounts_customuser_groups accounts_customuser_groups_customuser_id_group_id_c074bdcb_uniq; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts_customuser_groups
    ADD CONSTRAINT accounts_customuser_groups_customuser_id_group_id_c074bdcb_uniq UNIQUE (customuser_id, group_id);


--
-- Name: accounts_customuser_groups accounts_customuser_groups_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts_customuser_groups
    ADD CONSTRAINT accounts_customuser_groups_pkey PRIMARY KEY (id);


--
-- Name: accounts_customuser accounts_customuser_phone_number_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts_customuser
    ADD CONSTRAINT accounts_customuser_phone_number_key UNIQUE (phone_number);


--
-- Name: accounts_customuser accounts_customuser_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts_customuser
    ADD CONSTRAINT accounts_customuser_pkey PRIMARY KEY (id);


--
-- Name: accounts_customuser_user_permissions accounts_customuser_user_customuser_id_permission_9632a709_uniq; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts_customuser_user_permissions
    ADD CONSTRAINT accounts_customuser_user_customuser_id_permission_9632a709_uniq UNIQUE (customuser_id, permission_id);


--
-- Name: accounts_customuser_user_permissions accounts_customuser_user_permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts_customuser_user_permissions
    ADD CONSTRAINT accounts_customuser_user_permissions_pkey PRIMARY KEY (id);


--
-- Name: accounts_customuser accounts_customuser_username_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts_customuser
    ADD CONSTRAINT accounts_customuser_username_key UNIQUE (username);


--
-- Name: accounts_verificationtoken accounts_verificationtoken_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts_verificationtoken
    ADD CONSTRAINT accounts_verificationtoken_pkey PRIMARY KEY (id);


--
-- Name: auth_group auth_group_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auth_group
    ADD CONSTRAINT auth_group_name_key UNIQUE (name);


--
-- Name: auth_group_permissions auth_group_permissions_group_id_permission_id_0cd325b0_uniq; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auth_group_permissions
    ADD CONSTRAINT auth_group_permissions_group_id_permission_id_0cd325b0_uniq UNIQUE (group_id, permission_id);


--
-- Name: auth_group_permissions auth_group_permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auth_group_permissions
    ADD CONSTRAINT auth_group_permissions_pkey PRIMARY KEY (id);


--
-- Name: auth_group auth_group_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auth_group
    ADD CONSTRAINT auth_group_pkey PRIMARY KEY (id);


--
-- Name: auth_permission auth_permission_content_type_id_codename_01ab375a_uniq; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auth_permission
    ADD CONSTRAINT auth_permission_content_type_id_codename_01ab375a_uniq UNIQUE (content_type_id, codename);


--
-- Name: auth_permission auth_permission_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auth_permission
    ADD CONSTRAINT auth_permission_pkey PRIMARY KEY (id);


--
-- Name: core_notificationlog core_notificationlog_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.core_notificationlog
    ADD CONSTRAINT core_notificationlog_pkey PRIMARY KEY (id);


--
-- Name: django_admin_log django_admin_log_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.django_admin_log
    ADD CONSTRAINT django_admin_log_pkey PRIMARY KEY (id);


--
-- Name: django_content_type django_content_type_app_label_model_76bd3d3b_uniq; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.django_content_type
    ADD CONSTRAINT django_content_type_app_label_model_76bd3d3b_uniq UNIQUE (app_label, model);


--
-- Name: django_content_type django_content_type_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.django_content_type
    ADD CONSTRAINT django_content_type_pkey PRIMARY KEY (id);


--
-- Name: django_migrations django_migrations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.django_migrations
    ADD CONSTRAINT django_migrations_pkey PRIMARY KEY (id);


--
-- Name: django_session django_session_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.django_session
    ADD CONSTRAINT django_session_pkey PRIMARY KEY (session_key);


--
-- Name: fleet_car fleet_car_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fleet_car
    ADD CONSTRAINT fleet_car_pkey PRIMARY KEY (id);


--
-- Name: fleet_carbrand fleet_carbrand_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fleet_carbrand
    ADD CONSTRAINT fleet_carbrand_name_key UNIQUE (name);


--
-- Name: fleet_carbrand fleet_carbrand_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fleet_carbrand
    ADD CONSTRAINT fleet_carbrand_pkey PRIMARY KEY (id);


--
-- Name: rentals_rentalcontract rentals_rentalcontract_contract_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rentals_rentalcontract
    ADD CONSTRAINT rentals_rentalcontract_contract_code_key UNIQUE (contract_code);


--
-- Name: rentals_rentalcontract rentals_rentalcontract_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rentals_rentalcontract
    ADD CONSTRAINT rentals_rentalcontract_pkey PRIMARY KEY (id);


--
-- Name: accounts_customuser_groups_customuser_id_bc55088e; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX accounts_customuser_groups_customuser_id_bc55088e ON public.accounts_customuser_groups USING btree (customuser_id);


--
-- Name: accounts_customuser_groups_group_id_86ba5f9e; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX accounts_customuser_groups_group_id_86ba5f9e ON public.accounts_customuser_groups USING btree (group_id);


--
-- Name: accounts_customuser_phone_number_32c4e511_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX accounts_customuser_phone_number_32c4e511_like ON public.accounts_customuser USING btree (phone_number varchar_pattern_ops);


--
-- Name: accounts_customuser_user_permissions_customuser_id_0deaefae; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX accounts_customuser_user_permissions_customuser_id_0deaefae ON public.accounts_customuser_user_permissions USING btree (customuser_id);


--
-- Name: accounts_customuser_user_permissions_permission_id_aea3d0e5; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX accounts_customuser_user_permissions_permission_id_aea3d0e5 ON public.accounts_customuser_user_permissions USING btree (permission_id);


--
-- Name: accounts_customuser_username_722f3555_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX accounts_customuser_username_722f3555_like ON public.accounts_customuser USING btree (username varchar_pattern_ops);


--
-- Name: accounts_verificationtoken_user_id_5e23d165; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX accounts_verificationtoken_user_id_5e23d165 ON public.accounts_verificationtoken USING btree (user_id);


--
-- Name: auth_group_name_a6ea08ec_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX auth_group_name_a6ea08ec_like ON public.auth_group USING btree (name varchar_pattern_ops);


--
-- Name: auth_group_permissions_group_id_b120cbf9; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX auth_group_permissions_group_id_b120cbf9 ON public.auth_group_permissions USING btree (group_id);


--
-- Name: auth_group_permissions_permission_id_84c5c92e; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX auth_group_permissions_permission_id_84c5c92e ON public.auth_group_permissions USING btree (permission_id);


--
-- Name: auth_permission_content_type_id_2f476e4b; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX auth_permission_content_type_id_2f476e4b ON public.auth_permission USING btree (content_type_id);


--
-- Name: core_notificationlog_recipient_id_708a156e; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX core_notificationlog_recipient_id_708a156e ON public.core_notificationlog USING btree (recipient_id);


--
-- Name: django_admin_log_content_type_id_c4bce8eb; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX django_admin_log_content_type_id_c4bce8eb ON public.django_admin_log USING btree (content_type_id);


--
-- Name: django_admin_log_user_id_c564eba6; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX django_admin_log_user_id_c564eba6 ON public.django_admin_log USING btree (user_id);


--
-- Name: django_session_expire_date_a5c62663; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX django_session_expire_date_a5c62663 ON public.django_session USING btree (expire_date);


--
-- Name: django_session_session_key_c0390e0f_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX django_session_session_key_c0390e0f_like ON public.django_session USING btree (session_key varchar_pattern_ops);


--
-- Name: fleet_car_brand_id_fcb2053d; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX fleet_car_brand_id_fcb2053d ON public.fleet_car USING btree (brand_id);


--
-- Name: fleet_car_created_by_id_c31cb548; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX fleet_car_created_by_id_c31cb548 ON public.fleet_car USING btree (created_by_id);


--
-- Name: fleet_carbrand_name_1e311965_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX fleet_carbrand_name_1e311965_like ON public.fleet_carbrand USING btree (name varchar_pattern_ops);


--
-- Name: rental_overlap_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rental_overlap_idx ON public.rentals_rentalcontract USING btree (car_id, status, start_date, end_date);


--
-- Name: rentals_rentalcontract_car_id_1d2fb251; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rentals_rentalcontract_car_id_1d2fb251 ON public.rentals_rentalcontract USING btree (car_id);


--
-- Name: rentals_rentalcontract_contract_code_05dff93d_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rentals_rentalcontract_contract_code_05dff93d_like ON public.rentals_rentalcontract USING btree (contract_code varchar_pattern_ops);


--
-- Name: rentals_rentalcontract_customer_id_0492dd65; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rentals_rentalcontract_customer_id_0492dd65 ON public.rentals_rentalcontract USING btree (customer_id);


--
-- Name: rentals_rentalcontract_reviewed_by_id_aeb9db3c; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rentals_rentalcontract_reviewed_by_id_aeb9db3c ON public.rentals_rentalcontract USING btree (reviewed_by_id);


--
-- Name: accounts_customuser_user_permissions accounts_customuser__customuser_id_0deaefae_fk_accounts_; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts_customuser_user_permissions
    ADD CONSTRAINT accounts_customuser__customuser_id_0deaefae_fk_accounts_ FOREIGN KEY (customuser_id) REFERENCES public.accounts_customuser(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: accounts_customuser_groups accounts_customuser__customuser_id_bc55088e_fk_accounts_; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts_customuser_groups
    ADD CONSTRAINT accounts_customuser__customuser_id_bc55088e_fk_accounts_ FOREIGN KEY (customuser_id) REFERENCES public.accounts_customuser(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: accounts_customuser_user_permissions accounts_customuser__permission_id_aea3d0e5_fk_auth_perm; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts_customuser_user_permissions
    ADD CONSTRAINT accounts_customuser__permission_id_aea3d0e5_fk_auth_perm FOREIGN KEY (permission_id) REFERENCES public.auth_permission(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: accounts_customuser_groups accounts_customuser_groups_group_id_86ba5f9e_fk_auth_group_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts_customuser_groups
    ADD CONSTRAINT accounts_customuser_groups_group_id_86ba5f9e_fk_auth_group_id FOREIGN KEY (group_id) REFERENCES public.auth_group(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: accounts_verificationtoken accounts_verificatio_user_id_5e23d165_fk_accounts_; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts_verificationtoken
    ADD CONSTRAINT accounts_verificatio_user_id_5e23d165_fk_accounts_ FOREIGN KEY (user_id) REFERENCES public.accounts_customuser(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: auth_group_permissions auth_group_permissio_permission_id_84c5c92e_fk_auth_perm; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auth_group_permissions
    ADD CONSTRAINT auth_group_permissio_permission_id_84c5c92e_fk_auth_perm FOREIGN KEY (permission_id) REFERENCES public.auth_permission(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: auth_group_permissions auth_group_permissions_group_id_b120cbf9_fk_auth_group_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auth_group_permissions
    ADD CONSTRAINT auth_group_permissions_group_id_b120cbf9_fk_auth_group_id FOREIGN KEY (group_id) REFERENCES public.auth_group(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: auth_permission auth_permission_content_type_id_2f476e4b_fk_django_co; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auth_permission
    ADD CONSTRAINT auth_permission_content_type_id_2f476e4b_fk_django_co FOREIGN KEY (content_type_id) REFERENCES public.django_content_type(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: core_notificationlog core_notificationlog_recipient_id_708a156e_fk_accounts_; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.core_notificationlog
    ADD CONSTRAINT core_notificationlog_recipient_id_708a156e_fk_accounts_ FOREIGN KEY (recipient_id) REFERENCES public.accounts_customuser(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: django_admin_log django_admin_log_content_type_id_c4bce8eb_fk_django_co; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.django_admin_log
    ADD CONSTRAINT django_admin_log_content_type_id_c4bce8eb_fk_django_co FOREIGN KEY (content_type_id) REFERENCES public.django_content_type(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: django_admin_log django_admin_log_user_id_c564eba6_fk_accounts_customuser_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.django_admin_log
    ADD CONSTRAINT django_admin_log_user_id_c564eba6_fk_accounts_customuser_id FOREIGN KEY (user_id) REFERENCES public.accounts_customuser(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: fleet_car fleet_car_brand_id_fcb2053d_fk_fleet_carbrand_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fleet_car
    ADD CONSTRAINT fleet_car_brand_id_fcb2053d_fk_fleet_carbrand_id FOREIGN KEY (brand_id) REFERENCES public.fleet_carbrand(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: fleet_car fleet_car_created_by_id_c31cb548_fk_accounts_customuser_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fleet_car
    ADD CONSTRAINT fleet_car_created_by_id_c31cb548_fk_accounts_customuser_id FOREIGN KEY (created_by_id) REFERENCES public.accounts_customuser(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: rentals_rentalcontract rentals_rentalcontra_customer_id_0492dd65_fk_accounts_; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rentals_rentalcontract
    ADD CONSTRAINT rentals_rentalcontra_customer_id_0492dd65_fk_accounts_ FOREIGN KEY (customer_id) REFERENCES public.accounts_customuser(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: rentals_rentalcontract rentals_rentalcontra_reviewed_by_id_aeb9db3c_fk_accounts_; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rentals_rentalcontract
    ADD CONSTRAINT rentals_rentalcontra_reviewed_by_id_aeb9db3c_fk_accounts_ FOREIGN KEY (reviewed_by_id) REFERENCES public.accounts_customuser(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: rentals_rentalcontract rentals_rentalcontract_car_id_1d2fb251_fk_fleet_car_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rentals_rentalcontract
    ADD CONSTRAINT rentals_rentalcontract_car_id_1d2fb251_fk_fleet_car_id FOREIGN KEY (car_id) REFERENCES public.fleet_car(id) DEFERRABLE INITIALLY DEFERRED;


--
-- PostgreSQL database dump complete
--

\unrestrict mdDpMG2ayZCLwIn4KeQwZAm6nG4QF5XGefU3oUeAoxrjCmAb8t45BGRX6t7amUe

