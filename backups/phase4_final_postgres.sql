--
-- PostgreSQL database dump
--

\restrict rFramNxWdYzRm8PRNIR3EnPWDbzUPg6m3SqjYMZrSsHzzd39iCN89EZCuYrfdpP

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

ALTER TABLE IF EXISTS ONLY public.rentals_rentalquote DROP CONSTRAINT IF EXISTS rentals_rentalquote_user_id_4b079883_fk_accounts_customuser_id;
ALTER TABLE IF EXISTS ONLY public.rentals_rentalquote DROP CONSTRAINT IF EXISTS rentals_rentalquote_car_id_e7f260ae_fk_fleet_car_id;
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
DROP INDEX IF EXISTS public.unique_notification_event_key;
DROP INDEX IF EXISTS public.rentals_rentalquote_user_id_4b079883;
DROP INDEX IF EXISTS public.rentals_rentalquote_session_key_bec5a899_like;
DROP INDEX IF EXISTS public.rentals_rentalquote_session_key_bec5a899;
DROP INDEX IF EXISTS public.rentals_rentalquote_quote_id_e67a9888_like;
DROP INDEX IF EXISTS public.rentals_rentalquote_flow_id_e9df3c80_like;
DROP INDEX IF EXISTS public.rentals_rentalquote_car_id_e7f260ae;
DROP INDEX IF EXISTS public.rentals_rentalcontract_reviewed_by_id_aeb9db3c;
DROP INDEX IF EXISTS public.rentals_rentalcontract_demo_seed_key_b58b248f_like;
DROP INDEX IF EXISTS public.rentals_rentalcontract_customer_id_0492dd65;
DROP INDEX IF EXISTS public.rentals_rentalcontract_contract_code_05dff93d_like;
DROP INDEX IF EXISTS public.rentals_rentalcontract_car_id_1d2fb251;
DROP INDEX IF EXISTS public.rentals_ren_session_c0b9e7_idx;
DROP INDEX IF EXISTS public.rentals_ren_expires_2a3b33_idx;
DROP INDEX IF EXISTS public.rental_overlap_idx;
DROP INDEX IF EXISTS public.fleet_carbrand_name_1e311965_like;
DROP INDEX IF EXISTS public.fleet_car_demo_seed_key_3512f323_like;
DROP INDEX IF EXISTS public.fleet_car_created_by_id_c31cb548;
DROP INDEX IF EXISTS public.fleet_car_brand_id_fcb2053d;
DROP INDEX IF EXISTS public.django_session_session_key_c0390e0f_like;
DROP INDEX IF EXISTS public.django_session_expire_date_a5c62663;
DROP INDEX IF EXISTS public.django_admin_log_user_id_c564eba6;
DROP INDEX IF EXISTS public.django_admin_log_content_type_id_c4bce8eb;
DROP INDEX IF EXISTS public.core_notificationlog_recipient_id_708a156e;
DROP INDEX IF EXISTS public.core_notificationlog_event_key_35e4da55_like;
DROP INDEX IF EXISTS public.core_notificationlog_event_key_35e4da55;
DROP INDEX IF EXISTS public.core_notificationlog_demo_seed_key_d00dcc78_like;
DROP INDEX IF EXISTS public.auth_permission_content_type_id_2f476e4b;
DROP INDEX IF EXISTS public.auth_group_permissions_permission_id_84c5c92e;
DROP INDEX IF EXISTS public.auth_group_permissions_group_id_b120cbf9;
DROP INDEX IF EXISTS public.auth_group_name_a6ea08ec_like;
DROP INDEX IF EXISTS public.accounts_verificationtoken_user_id_5e23d165;
DROP INDEX IF EXISTS public.accounts_verificationtoken_token_d6b64505_like;
DROP INDEX IF EXISTS public.accounts_verificationtoken_token_d6b64505;
DROP INDEX IF EXISTS public.accounts_customuser_username_722f3555_like;
DROP INDEX IF EXISTS public.accounts_customuser_user_permissions_permission_id_aea3d0e5;
DROP INDEX IF EXISTS public.accounts_customuser_user_permissions_customuser_id_0deaefae;
DROP INDEX IF EXISTS public.accounts_customuser_phone_number_32c4e511_like;
DROP INDEX IF EXISTS public.accounts_customuser_groups_group_id_86ba5f9e;
DROP INDEX IF EXISTS public.accounts_customuser_groups_customuser_id_bc55088e;
DROP INDEX IF EXISTS public.accounts_customuser_demo_seed_key_011974e0_like;
ALTER TABLE IF EXISTS ONLY public.rentals_rentalquote DROP CONSTRAINT IF EXISTS rentals_rentalquote_quote_id_key;
ALTER TABLE IF EXISTS ONLY public.rentals_rentalquote DROP CONSTRAINT IF EXISTS rentals_rentalquote_pkey;
ALTER TABLE IF EXISTS ONLY public.rentals_rentalquote DROP CONSTRAINT IF EXISTS rentals_rentalquote_flow_id_key;
ALTER TABLE IF EXISTS ONLY public.rentals_rentalcontract DROP CONSTRAINT IF EXISTS rentals_rentalcontract_pkey;
ALTER TABLE IF EXISTS ONLY public.rentals_rentalcontract DROP CONSTRAINT IF EXISTS rentals_rentalcontract_demo_seed_key_key;
ALTER TABLE IF EXISTS ONLY public.rentals_rentalcontract DROP CONSTRAINT IF EXISTS rentals_rentalcontract_contract_code_key;
ALTER TABLE IF EXISTS ONLY public.rentals_rentalcontract DROP CONSTRAINT IF EXISTS rental_approved_no_overlap;
ALTER TABLE IF EXISTS ONLY public.fleet_carbrand DROP CONSTRAINT IF EXISTS fleet_carbrand_pkey;
ALTER TABLE IF EXISTS ONLY public.fleet_carbrand DROP CONSTRAINT IF EXISTS fleet_carbrand_name_key;
ALTER TABLE IF EXISTS ONLY public.fleet_car DROP CONSTRAINT IF EXISTS fleet_car_pkey;
ALTER TABLE IF EXISTS ONLY public.fleet_car DROP CONSTRAINT IF EXISTS fleet_car_demo_seed_key_key;
ALTER TABLE IF EXISTS ONLY public.django_session DROP CONSTRAINT IF EXISTS django_session_pkey;
ALTER TABLE IF EXISTS ONLY public.django_migrations DROP CONSTRAINT IF EXISTS django_migrations_pkey;
ALTER TABLE IF EXISTS ONLY public.django_content_type DROP CONSTRAINT IF EXISTS django_content_type_pkey;
ALTER TABLE IF EXISTS ONLY public.django_content_type DROP CONSTRAINT IF EXISTS django_content_type_app_label_model_76bd3d3b_uniq;
ALTER TABLE IF EXISTS ONLY public.django_admin_log DROP CONSTRAINT IF EXISTS django_admin_log_pkey;
ALTER TABLE IF EXISTS ONLY public.core_notificationlog DROP CONSTRAINT IF EXISTS core_notificationlog_pkey;
ALTER TABLE IF EXISTS ONLY public.core_notificationlog DROP CONSTRAINT IF EXISTS core_notificationlog_demo_seed_key_key;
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
ALTER TABLE IF EXISTS ONLY public.accounts_customuser DROP CONSTRAINT IF EXISTS accounts_customuser_demo_seed_key_key;
DROP TABLE IF EXISTS public.rentals_rentalquote;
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
DROP EXTENSION IF EXISTS btree_gist;
--
-- Name: btree_gist; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS btree_gist WITH SCHEMA public;


--
-- Name: EXTENSION btree_gist; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON EXTENSION btree_gist IS 'support for indexing common datatypes in GiST';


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
    is_phone_verified boolean NOT NULL,
    demo_seed_key character varying(64)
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
    target_value character varying(255) NOT NULL,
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
    recipient_id bigint NOT NULL,
    event_key character varying(120) NOT NULL,
    status character varying(16) NOT NULL,
    demo_seed_key character varying(64)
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
    latitude double precision,
    longitude double precision,
    image character varying(100),
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    created_by_id bigint,
    brand_id bigint NOT NULL,
    version integer NOT NULL,
    demo_image character varying(255) NOT NULL,
    demo_seed_key character varying(64),
    CONSTRAINT car_capacity_range CHECK (((capacity >= 1) AND (capacity <= 30))),
    CONSTRAINT car_daily_price_positive CHECK ((daily_price > (0)::numeric)),
    CONSTRAINT car_latitude_range CHECK (((latitude IS NULL) OR ((latitude >= ('-90.0'::numeric)::double precision) AND (latitude <= (90.0)::double precision)))),
    CONSTRAINT car_longitude_range CHECK (((longitude IS NULL) OR ((longitude >= ('-180.0'::numeric)::double precision) AND (longitude <= (180.0)::double precision)))),
    CONSTRAINT car_status_valid CHECK (((status)::text = ANY ((ARRAY['AVAILABLE'::character varying, 'MAINTENANCE'::character varying, 'RENTED'::character varying])::text[]))),
    CONSTRAINT car_year_gregorian_range CHECK (((year >= 1990) AND (year <= 2100))),
    CONSTRAINT fleet_car_capacity_check CHECK ((capacity >= 0)),
    CONSTRAINT fleet_car_version_check CHECK ((version >= 0)),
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
    reviewed_by_id bigint,
    demo_seed_key character varying(64),
    CONSTRAINT rental_daily_rate_positive CHECK ((daily_rate_snapshot > (0)::numeric)),
    CONSTRAINT rental_end_after_start CHECK ((end_date > start_date)),
    CONSTRAINT rental_status_valid CHECK (((status)::text = ANY ((ARRAY['PENDING'::character varying, 'APPROVED'::character varying, 'REJECTED'::character varying, 'CANCELLED'::character varying, 'COMPLETED'::character varying])::text[]))),
    CONSTRAINT rental_total_price_positive CHECK ((total_price > (0)::numeric))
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
-- Name: rentals_rentalquote; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.rentals_rentalquote (
    id bigint NOT NULL,
    quote_id character varying(64) NOT NULL,
    flow_id character varying(64) NOT NULL,
    session_key character varying(64) NOT NULL,
    kind character varying(24) NOT NULL,
    daily_rate numeric(12,0) NOT NULL,
    previous_rate numeric(12,0),
    start_date date,
    end_date date,
    days integer NOT NULL,
    total_price numeric(14,0) NOT NULL,
    reason character varying(64) NOT NULL,
    errors_json jsonb NOT NULL,
    form_data_json jsonb NOT NULL,
    created_at_ts double precision NOT NULL,
    expires_at_ts double precision NOT NULL,
    consumed boolean NOT NULL,
    car_id bigint NOT NULL,
    user_id bigint NOT NULL,
    CONSTRAINT rentals_rentalquote_days_check CHECK ((days >= 0))
);


--
-- Name: rentals_rentalquote_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.rentals_rentalquote ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.rentals_rentalquote_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Data for Name: accounts_customuser; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.accounts_customuser (id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined, role, phone_number, national_code, is_email_verified, is_phone_verified, demo_seed_key) FROM stdin;
1	!hwcoBJpxGNumeQymVhhcJEiWEhzE7aLqloshSUcQ	\N	t	manager1	سروش	حامدی	manager1@example.com	t	t	2026-12-17 01:51:31.973273+03:30	MANAGER	09121111111	0011223344	t	t	demo:user:manager1
2	!hwcoBJpxGNumeQymVhhcJEiWEhzE7aLqloshSUcQ	\N	f	manager2	نورا	نورس فرد	manager2@example.com	t	t	2026-12-17 01:51:32.164905+03:30	MANAGER	09122222222	0022334455	t	t	demo:user:manager2
3	!hwcoBJpxGNumeQymVhhcJEiWEhzE7aLqloshSUcQ	\N	f	customer1	علی	محمدی	ali@example.com	f	t	2026-12-17 01:51:32.341909+03:30	CUSTOMER	09123333333	0033445566	t	f	demo:user:customer1
4	!hwcoBJpxGNumeQymVhhcJEiWEhzE7aLqloshSUcQ	\N	f	customer2	سارا	کریمی	sara@example.com	f	t	2026-12-17 01:51:32.502798+03:30	CUSTOMER	09124444444	0044556677	t	f	demo:user:customer2
5	!hwcoBJpxGNumeQymVhhcJEiWEhzE7aLqloshSUcQ	\N	f	customer3	رضا	صادقی	reza@example.com	f	t	2026-12-17 01:51:32.663606+03:30	CUSTOMER	09125555555	0055667788	t	f	demo:user:customer3
6	!hwcoBJpxGNumeQymVhhcJEiWEhzE7aLqloshSUcQ	\N	f	customer4	مریم	احمدی	maryam@example.com	f	t	2026-12-17 01:51:32.831805+03:30	CUSTOMER	09126666666	0066778899	t	f	demo:user:customer4
\.


--
-- Data for Name: accounts_customuser_groups; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.accounts_customuser_groups (id, customuser_id, group_id) FROM stdin;
1	1	1
3	2	1
5	3	2
7	4	2
9	5	2
11	6	2
\.


--
-- Data for Name: accounts_customuser_user_permissions; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.accounts_customuser_user_permissions (id, customuser_id, permission_id) FROM stdin;
\.


--
-- Data for Name: accounts_verificationtoken; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.accounts_verificationtoken (id, token, token_type, created_at, expires_at, is_used, user_id, failed_attempts, target_value) FROM stdin;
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
3	1	32
4	1	33
5	1	34
6	1	35
7	1	36
8	1	37
9	1	29
10	1	30
11	2	41
12	2	38
13	2	39
14	1	38
15	1	39
16	1	41
17	1	42
18	1	43
19	1	51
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
37	امکان مدیریت کامل ناوگان خودرو	9	can_manage_fleet
38	Can add قرارداد اجاره	10	add_rentalcontract
39	Can change قرارداد اجاره	10	change_rentalcontract
40	Can delete قرارداد اجاره	10	delete_rentalcontract
41	Can view قرارداد اجاره	10	view_rentalcontract
42	امکان بررسی، تأیید یا رد قراردادهای اجاره	10	can_review_rental
43	امکان ثبت بازگشت خودرو و اتمام قرارداد	10	can_complete_rental
44	Can add پیش‌فاکتور رزرو	11	add_rentalquote
45	Can change پیش‌فاکتور رزرو	11	change_rentalquote
46	Can delete پیش‌فاکتور رزرو	11	delete_rentalquote
47	Can view پیش‌فاکتور رزرو	11	view_rentalquote
48	Can add گزارش اعلان	12	add_notificationlog
49	Can change گزارش اعلان	12	change_notificationlog
50	Can delete گزارش اعلان	12	delete_notificationlog
51	Can view گزارش اعلان	12	view_notificationlog
\.


--
-- Data for Name: core_notificationlog; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.core_notificationlog (id, channel, subject, message, is_sent, created_at, recipient_id, event_key, status, demo_seed_key) FROM stdin;
1	EMAIL	تأیید قرارداد اجاره خودرو	نمونه اعلان ایمیل تایید رزرو در محیط نمایشی رهسپار.	f	2026-12-17 01:51:33.094798+03:30	3	seed:demo:email:1	SIMULATED	demo:notif:email:1
2	SMS	شبیه‌سازی پیامک رزرو	نمونه ثبت پیامک شبیه‌سازی‌شده (بدون ارسال واقعی).	f	2026-12-17 01:51:33.096329+03:30	3	seed:demo:sms:1	SIMULATED	demo:notif:sms:1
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
11	rentals	rentalquote
12	core	notificationlog
\.


--
-- Data for Name: django_migrations; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.django_migrations (id, app, name, applied) FROM stdin;
1	contenttypes	0001_initial	2026-12-17 01:51:30.691962+03:30
2	contenttypes	0002_remove_content_type_name	2026-12-17 01:51:30.695897+03:30
3	auth	0001_initial	2026-12-17 01:51:30.715369+03:30
4	auth	0002_alter_permission_name_max_length	2026-12-17 01:51:30.718506+03:30
5	auth	0003_alter_user_email_max_length	2026-12-17 01:51:30.721536+03:30
6	auth	0004_alter_user_username_opts	2026-12-17 01:51:30.724129+03:30
7	auth	0005_alter_user_last_login_null	2026-12-17 01:51:30.726638+03:30
8	auth	0006_require_contenttypes_0002	2026-12-17 01:51:30.727243+03:30
9	auth	0007_alter_validators_add_error_messages	2026-12-17 01:51:30.729857+03:30
10	auth	0008_alter_user_username_max_length	2026-12-17 01:51:30.732331+03:30
11	auth	0009_alter_user_last_name_max_length	2026-12-17 01:51:30.734691+03:30
12	auth	0010_alter_group_name_max_length	2026-12-17 01:51:30.737756+03:30
13	auth	0011_update_proxy_permissions	2026-12-17 01:51:30.740274+03:30
14	auth	0012_alter_user_first_name_max_length	2026-12-17 01:51:30.74259+03:30
15	accounts	0001_initial	2026-12-17 01:51:30.776831+03:30
16	accounts	0002_alter_customuser_managers	2026-12-17 01:51:30.780744+03:30
17	accounts	0003_verificationtoken_failed_attempts	2026-12-17 01:51:30.786373+03:30
18	accounts	0004_verificationtoken_target_value_and_more	2026-12-17 01:51:30.794842+03:30
19	accounts	0005_invalidate_legacy_unhashed_tokens	2026-12-17 01:51:30.802345+03:30
20	accounts	0006_customuser_demo_seed_key	2026-12-17 01:51:30.808267+03:30
21	admin	0001_initial	2026-12-17 01:51:30.821184+03:30
22	admin	0002_logentry_remove_auto_add	2026-12-17 01:51:30.825783+03:30
23	admin	0003_logentry_add_action_flag_choices	2026-12-17 01:51:30.8305+03:30
24	fleet	0001_initial	2026-12-17 01:51:30.847547+03:30
25	rentals	0001_initial	2026-12-17 01:51:30.864961+03:30
26	fleet	0002_alter_car_brand_alter_car_image_alter_car_year_and_more	2026-12-17 01:51:30.88301+03:30
27	rentals	0002_alter_rentalcontract_car_and_more	2026-12-17 01:51:30.902052+03:30
28	rentals	0003_alter_rentalcontract_options	2026-12-17 01:51:30.912461+03:30
29	fleet	0003_alter_car_options	2026-12-17 01:51:30.91857+03:30
30	fleet	0004_alter_car_latitude_alter_car_longitude_and_more	2026-12-17 01:51:30.983945+03:30
31	rentals	0004_rentalcontract_rental_end_after_start_and_more	2026-12-17 01:51:31.007766+03:30
32	rentals	0005_rentalcontract_rental_approved_no_overlap	2026-12-17 01:51:31.057378+03:30
33	fleet	0005_car_version	2026-12-17 01:51:31.072567+03:30
34	fleet	0006_car_demo_image	2026-12-17 01:51:31.079782+03:30
35	fleet	0007_car_demo_seed_key	2026-12-17 01:51:31.08728+03:30
36	rentals	0006_rentalcontract_demo_seed_key_rentalquote	2026-12-17 01:51:31.113047+03:30
37	core	0001_initial	2026-12-17 01:51:31.126744+03:30
38	core	0002_notificationlog_event_key_notificationlog_status_and_more	2026-12-17 01:51:31.174332+03:30
39	core	0003_alter_notificationlog_status	2026-12-17 01:51:31.194096+03:30
40	core	0004_fix_historical_notification_status	2026-12-17 01:51:31.208791+03:30
41	core	0005_notificationlog_demo_seed_key	2026-12-17 01:51:31.218286+03:30
42	core	0006_backfill_verified_demo_seed_keys	2026-12-17 01:51:31.275617+03:30
43	sessions	0001_initial	2026-12-17 01:51:31.280628+03:30
\.


--
-- Data for Name: django_session; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.django_session (session_key, session_data, expire_date) FROM stdin;
\.


--
-- Data for Name: fleet_car; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.fleet_car (id, model_name, year, daily_price, capacity, features, status, pickup_address, latitude, longitude, image, created_at, updated_at, created_by_id, brand_id, version, demo_image, demo_seed_key) FROM stdin;
1	206	2021	1100000	5	گیربکس دستی ۵ دنده، مصرف سوخت اقتصادی، کولر و بخاری، دو کیسه هوا، مناسب تردد شهری	AVAILABLE	تبریز، میدان ساعت (محدوده تحویل عمومی)	38.0741	46.2966		2026-12-17 01:51:33.013012+03:30	2026-12-17 01:51:33.013018+03:30	1	1	1	demo_cars/peugeot_206.webp	demo:car:tabriz-peugeot-206
2	Elantra	2023	4600000	5	گیربکس اتوماتیک، نمایشگر لمسی، دوربین دنده عقب، کروز کنترل، ورود بدون کلید	AVAILABLE	تبریز، میدان ائل‌گلی، بلوار شهید باکری (محدوده تحویل عمومی)	38.0279	46.3646		2026-12-17 01:51:33.015354+03:30	2026-12-17 01:51:33.015359+03:30	1	6	1	demo_cars/hyundai_elantra.webp	demo:car:tabriz-hyundai-elantra
3	RAV4	2022	7800000	5	شاسی‌بلند دو دیفرانسیل، سیستم کمک‌راننده، دوربین ۳۶۰ درجه، تهویه دوگانه، سانروف	AVAILABLE	تبریز، بلوار ۲۹ بهمن، میدان راهنمایی (محدوده تحویل عمومی)	38.0598	46.3324		2026-12-17 01:51:33.016854+03:30	2026-12-17 01:51:33.016859+03:30	1	5	1	demo_cars/toyota_rav4.webp	demo:car:tabriz-toyota-rav4
4	530i	2022	14500000	5	موتور ۲ لیتری توربو، گیربکس ۸ سرعته اتوماتیک، صندلی چرم برقی، سانروف، رادار نقطه کور	RENTED	تبریز، میدان جهاد / نصف‌راه (محدوده تحویل عمومی)	38.0685	46.2562		2026-12-17 01:51:33.018223+03:30	2026-12-17 01:51:33.018228+03:30	1	9	1	demo_cars/bmw_530i.webp	demo:car:tabriz-bmw-530i
5	207	2023	1450000	5	فرمان برقی، نمایشگر لمسی، دوربین دنده عقب، کروز کنترل، چراغ روشنایی روز	AVAILABLE	تهران، میدان ونک، ضلع شمالی (محدوده تحویل عمومی)	35.7574	51.4104		2026-12-17 01:51:33.019684+03:30	2026-12-17 01:51:33.019688+03:30	1	1	1	demo_cars/peugeot_207.webp	demo:car:tehran-peugeot-207
6	Dena	2022	1750000	5	کروز کنترل، صندلی برقی جلو، نمایشگر مالتی‌مدیا، تهویه اتوماتیک، رینگ آلومینیومی	AVAILABLE	تهران، میدان آزادی، حاشیه بوستان المهدی (محدوده تحویل عمومی)	35.6997	51.338		2026-12-17 01:51:33.021161+03:30	2026-12-17 01:51:33.021166+03:30	1	3	1	demo_cars/dena_plus.webp	demo:car:tehran-ikco-dena
7	Camry	2023	6200000	5	سواری نرم سدان خانوادگی، تهویه دوگانه، کروز کنترل هوشمند، دوربین عقب، سنسور پارک	AVAILABLE	تهران، میدان تجریش، ابتدای خیابان ولیعصر (محدوده تحویل عمومی)	35.807	51.4287		2026-12-17 01:51:33.022742+03:30	2026-12-17 01:51:33.022747+03:30	1	5	1	demo_cars/toyota_camry.webp	demo:car:tehran-toyota-camry
8	C200	2018	9800000	5	گیربکس اتوماتیک، صندلی چرم، کروز کنترل، سیستم پایداری الکترونیکی، سنسور باران	AVAILABLE	تهران، تقاطع بلوار کشاورز و خیابان کارگر (محدوده تحویل عمومی)	35.7097	51.3905		2026-12-17 01:51:33.024217+03:30	2026-12-17 01:51:33.024222+03:30	1	10	1	demo_cars/mercedes_c200.webp	demo:car:tehran-mercedes-c200
9	Quik	2023	1050000	5	هاچ‌بک کراس شهری، فرمان دی‌کات، سنسور دنده عقب، رینگ آلومینیومی، مصرف اقتصادی	AVAILABLE	مشهد، میدان پارک، ابتدای بلوار وکیل‌آباد (محدوده تحویل عمومی)	36.3119	59.5326		2026-12-17 01:51:33.025715+03:30	2026-12-17 01:51:33.02572+03:30	1	2	1	demo_cars/saipa_quik.webp	demo:car:mashhad-saipa-quik
10	Tara	2024	2100000	5	گیربکس ۶ سرعته اتوماتیک، کنترل پایداری ESP، کی‌لس استارتر، کروز کنترل، ۴ کیسه هوا	RENTED	مشهد، بلوار سجاد، چهارراه بزرگمهر (محدوده تحویل عمومی)	36.3156	59.5665		2026-12-17 01:51:33.02714+03:30	2026-12-17 01:51:33.027145+03:30	1	3	1	demo_cars/ikco_tara.webp	demo:car:mashhad-ikco-tara
11	Optima	2018	4900000	5	صندلی برقی با حافظه، سقف پانوراما، گرمکن و سردکن صندلی، استارت دکمه‌ای	AVAILABLE	مشهد، میدان شهدا، حاشیه خیابان توحید (محدوده تحویل عمومی)	36.2981	59.6064		2026-12-17 01:51:33.028763+03:30	2026-12-17 01:51:33.028768+03:30	1	7	1	demo_cars/kia_optima.webp	demo:car:mashhad-kia-optima
12	Sportage	2020	5900000	5	شاسی‌بلند شهری، سقف پانوراما، تهویه اتوماتیک دوگانه، در حال سرویس دوره‌ای	MAINTENANCE	مشهد، میدان فردوسی، بلوار ملک‌آباد (محدوده تحویل عمومی)	36.3195	59.5831		2026-12-17 01:51:33.030381+03:30	2026-12-17 01:51:33.030386+03:30	1	7	1	demo_cars/kia_sportage.webp	demo:car:mashhad-kia-sportage
13	Shahin	2024	1950000	5	موتور توربوشارژ، گیربکس اتوماتیک CVT، سانروف، استارت دکمه‌ای، دوربین عقب	AVAILABLE	اصفهان، حاشیه سی‌وسه‌پل، ابتدای چهارباغ بالا (محدوده تحویل عمومی)	32.6447	51.6675		2026-12-17 01:51:33.031803+03:30	2026-12-17 01:51:33.031808+03:30	1	2	1	demo_cars/saipa_shahin.webp	demo:car:isfahan-saipa-shahin
14	Corolla	2023	4700000	5	مصرف سوخت بسیار کم، کروز کنترل تطبیقی، نمایشگر لمسی، ایمنی استاندارد تویوتا	AVAILABLE	اصفهان، میدان آزادی، دروازه شیراز (محدوده تحویل عمومی)	32.6256	51.6645		2026-12-17 01:51:33.033318+03:30	2026-12-17 01:51:33.033323+03:30	1	5	1	demo_cars/toyota_corolla.webp	demo:car:isfahan-toyota-corolla
15	Tucson	2020	5800000	5	شاسی‌بلند خانوادگی، سقف پانوراما، صندوق برقی، کنترل سرازیری، کروز کنترل	AVAILABLE	اصفهان، میدان انقلاب، ابتدای خیابان مطهری (محدوده تحویل عمومی)	32.6487	51.6612		2026-12-17 01:51:33.034797+03:30	2026-12-17 01:51:33.034802+03:30	1	6	1	demo_cars/hyundai_tucson.webp	demo:car:isfahan-hyundai-tucson
16	ES 350	2022	13800000	5	سدان لوکس ۶ سیلندر، عایق‌بندی صوتی ممتاز، صندلی چرم برقی، سیستم صوتی لوکس، سانروف	AVAILABLE	اصفهان، بلوار آیینه‌خانه، حاشیه پل فردوسی (محدوده تحویل عمومی)	32.6406	51.6743		2026-12-17 01:51:33.036365+03:30	2026-12-17 01:51:33.036371+03:30	1	11	1	demo_cars/lexus_es.webp	demo:car:isfahan-lexus-es350
17	Megane	2019	3600000	5	هاچ‌بک اروپایی اسپرت، فرمان‌پذیری دقیق، نمایشگر لمسی، سنسورهای ایمنی کامل	AVAILABLE	شیراز، میدان ارم، بلوار دانشجو (محدوده تحویل عمومی)	29.6348	52.5236		2026-12-17 01:51:33.038267+03:30	2026-12-17 01:51:33.038273+03:30	1	4	1	demo_cars/renault_megane.webp	demo:car:shiraz-renault-megane
18	Sonata	2023	6100000	5	طراحی مدرن نسل هشتم، اتوهلد، ترمز دستی برقی، سنسور نقطه کور، تهویه دوگانه	AVAILABLE	شیراز، بلوار زند، تقاطع میدان نمازی (محدوده تحویل عمومی)	29.6267	52.5222		2026-12-17 01:51:33.0399+03:30	2026-12-17 01:51:33.039906+03:30	1	6	1	demo_cars/hyundai_sonata.webp	demo:car:shiraz-hyundai-sonata
19	X-Trail	2024	7900000	7	شاسی‌بلند ۷ نفره خانوادگی، دو دیفرانسیل هوشمند، چک فنی دوره‌ای	MAINTENANCE	شیراز، معالی‌آباد، ابتدای بلوار شریعتی (محدوده تحویل عمومی)	29.6561	52.4792		2026-12-17 01:51:33.041458+03:30	2026-12-17 01:51:33.041463+03:30	1	8	1	demo_cars/nissan_x_trail.webp	demo:car:shiraz-nissan-xtrail
20	GT86	2019	8500000	4	کوپه اسپرت دیفرانسیل عقب، ۴ نفره، گیربکس اتوماتیک با پدال شیفتر، هندلینگ دقیق	AVAILABLE	شیراز، دروازه قرآن، بلوار هفت‌تنان (محدوده تحویل عمومی)	29.6352	52.5612		2026-12-17 01:51:33.04358+03:30	2026-12-17 01:51:33.043585+03:30	1	5	1	demo_cars/toyota_gt86.webp	demo:car:shiraz-toyota-gt86
\.


--
-- Data for Name: fleet_carbrand; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.fleet_carbrand (id, name, country, logo, created_at) FROM stdin;
1	پژو	فرانسه		2026-12-17 01:51:32.999433+03:30
2	سایپا	ایران		2026-12-17 01:51:33.000822+03:30
3	ایران‌خودرو	ایران		2026-12-17 01:51:33.001824+03:30
4	رنو	فرانسه		2026-12-17 01:51:33.002531+03:30
5	تویوتا	ژاپن		2026-12-17 01:51:33.003227+03:30
6	هیوندای	کره جنوبی		2026-12-17 01:51:33.003893+03:30
7	کیا	کره جنوبی		2026-12-17 01:51:33.00456+03:30
8	نیسان	ژاپن		2026-12-17 01:51:33.005307+03:30
9	بی‌ام‌و	آلمان		2026-12-17 01:51:33.005999+03:30
10	مرسدس بنز	آلمان		2026-12-17 01:51:33.006752+03:30
11	لکسوس	ژاپن		2026-12-17 01:51:33.00764+03:30
\.


--
-- Data for Name: rentals_rentalcontract; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.rentals_rentalcontract (id, contract_code, start_date, end_date, daily_rate_snapshot, total_price, status, manager_note, created_at, updated_at, car_id, customer_id, reviewed_by_id, demo_seed_key) FROM stdin;
1	CR-SEED-ACT-BMW	2026-12-16	2026-12-21	14500000	72500000	APPROVED	قرارداد تایید و خودرو در تبریز تحویل مشتری گردید.	2026-12-17 01:51:33.061592+03:30	2026-12-17 01:51:33.061597+03:30	4	3	1	demo:contract:SEED-ACT-BMW
2	CR-SEED-ACT-TARA	2026-12-15	2026-12-19	2100000	8400000	APPROVED	مدارک و کلید خودرو در مشهد تحویل شد.	2026-12-17 01:51:33.066803+03:30	2026-12-17 01:51:33.066808+03:30	10	4	1	demo:contract:SEED-ACT-TARA
3	CR-SEED-FUT-RAV4	2026-12-27	2026-12-30	7800000	23400000	APPROVED	رزرو آینده تایید شده است.	2026-12-17 01:51:33.069935+03:30	2026-12-17 01:51:33.06994+03:30	3	5	1	demo:contract:SEED-FUT-RAV4
4	CR-SEED-FUT-LEX	2026-12-29	2027-01-01	13800000	41400000	APPROVED	رزرو آینده تایید شده است.	2026-12-17 01:51:33.072167+03:30	2026-12-17 01:51:33.072172+03:30	16	6	1	demo:contract:SEED-FUT-LEX
5	CR-SEED-PND-DENA	2026-12-20	2026-12-23	1750000	5250000	PENDING		2026-12-17 01:51:33.076047+03:30	2026-12-17 01:51:33.076054+03:30	6	3	\N	demo:contract:SEED-PND-DENA
6	CR-SEED-PND-CAMRY	2026-12-22	2026-12-25	6200000	18600000	PENDING		2026-12-17 01:51:33.080618+03:30	2026-12-17 01:51:33.080624+03:30	7	4	\N	demo:contract:SEED-PND-CAMRY
7	CR-SEED-PND-COR	2026-12-21	2026-12-24	4700000	14100000	PENDING		2026-12-17 01:51:33.084604+03:30	2026-12-17 01:51:33.084611+03:30	14	5	\N	demo:contract:SEED-PND-COR
8	CR-SEED-CMP-207	2026-12-05	2026-12-08	1450000	4350000	COMPLETED	خودرو سالم و سر وقت بازگشت داده شد.	2026-12-17 01:51:33.086212+03:30	2026-12-17 01:51:33.086216+03:30	5	4	1	demo:contract:SEED-CMP-207
9	CR-SEED-CMP-TUC	2026-12-09	2026-12-12	5800000	17400000	COMPLETED	بازگشت ثبت و وضعیت به آماده اجاره منتقل شد.	2026-12-17 01:51:33.087686+03:30	2026-12-17 01:51:33.087689+03:30	15	6	1	demo:contract:SEED-CMP-TUC
10	CR-SEED-CAN-MEG	2027-01-06	2027-01-08	3600000	7200000	CANCELLED		2026-12-17 01:51:33.089126+03:30	2026-12-17 01:51:33.08913+03:30	17	3	\N	demo:contract:SEED-CAN-MEG
11	CR-SEED-REJ-C200	2026-12-11	2026-12-13	9800000	19600000	REJECTED	به‌دلیل تکمیل ظرفیت بیمه در بازه انتخابی رد شد.	2026-12-17 01:51:33.090536+03:30	2026-12-17 01:51:33.090539+03:30	8	5	1	demo:contract:SEED-REJ-C200
\.


--
-- Data for Name: rentals_rentalquote; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.rentals_rentalquote (id, quote_id, flow_id, session_key, kind, daily_rate, previous_rate, start_date, end_date, days, total_price, reason, errors_json, form_data_json, created_at_ts, expires_at_ts, consumed, car_id, user_id) FROM stdin;
\.


--
-- Name: accounts_customuser_groups_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.accounts_customuser_groups_id_seq', 12, true);


--
-- Name: accounts_customuser_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.accounts_customuser_id_seq', 6, true);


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

SELECT pg_catalog.setval('public.auth_permission_id_seq', 51, true);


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

SELECT pg_catalog.setval('public.django_content_type_id_seq', 12, true);


--
-- Name: django_migrations_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.django_migrations_id_seq', 43, true);


--
-- Name: fleet_car_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fleet_car_id_seq', 20, true);


--
-- Name: fleet_carbrand_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fleet_carbrand_id_seq', 11, true);


--
-- Name: rentals_rentalcontract_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.rentals_rentalcontract_id_seq', 11, true);


--
-- Name: rentals_rentalquote_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.rentals_rentalquote_id_seq', 1, false);


--
-- Name: accounts_customuser accounts_customuser_demo_seed_key_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts_customuser
    ADD CONSTRAINT accounts_customuser_demo_seed_key_key UNIQUE (demo_seed_key);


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
-- Name: core_notificationlog core_notificationlog_demo_seed_key_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.core_notificationlog
    ADD CONSTRAINT core_notificationlog_demo_seed_key_key UNIQUE (demo_seed_key);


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
-- Name: fleet_car fleet_car_demo_seed_key_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fleet_car
    ADD CONSTRAINT fleet_car_demo_seed_key_key UNIQUE (demo_seed_key);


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
-- Name: rentals_rentalcontract rental_approved_no_overlap; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rentals_rentalcontract
    ADD CONSTRAINT rental_approved_no_overlap EXCLUDE USING gist (daterange(start_date, end_date, '[)'::text) WITH &&, car_id WITH =) WHERE (((status)::text = 'APPROVED'::text));


--
-- Name: rentals_rentalcontract rentals_rentalcontract_contract_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rentals_rentalcontract
    ADD CONSTRAINT rentals_rentalcontract_contract_code_key UNIQUE (contract_code);


--
-- Name: rentals_rentalcontract rentals_rentalcontract_demo_seed_key_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rentals_rentalcontract
    ADD CONSTRAINT rentals_rentalcontract_demo_seed_key_key UNIQUE (demo_seed_key);


--
-- Name: rentals_rentalcontract rentals_rentalcontract_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rentals_rentalcontract
    ADD CONSTRAINT rentals_rentalcontract_pkey PRIMARY KEY (id);


--
-- Name: rentals_rentalquote rentals_rentalquote_flow_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rentals_rentalquote
    ADD CONSTRAINT rentals_rentalquote_flow_id_key UNIQUE (flow_id);


--
-- Name: rentals_rentalquote rentals_rentalquote_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rentals_rentalquote
    ADD CONSTRAINT rentals_rentalquote_pkey PRIMARY KEY (id);


--
-- Name: rentals_rentalquote rentals_rentalquote_quote_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rentals_rentalquote
    ADD CONSTRAINT rentals_rentalquote_quote_id_key UNIQUE (quote_id);


--
-- Name: accounts_customuser_demo_seed_key_011974e0_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX accounts_customuser_demo_seed_key_011974e0_like ON public.accounts_customuser USING btree (demo_seed_key varchar_pattern_ops);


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
-- Name: accounts_verificationtoken_token_d6b64505; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX accounts_verificationtoken_token_d6b64505 ON public.accounts_verificationtoken USING btree (token);


--
-- Name: accounts_verificationtoken_token_d6b64505_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX accounts_verificationtoken_token_d6b64505_like ON public.accounts_verificationtoken USING btree (token varchar_pattern_ops);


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
-- Name: core_notificationlog_demo_seed_key_d00dcc78_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX core_notificationlog_demo_seed_key_d00dcc78_like ON public.core_notificationlog USING btree (demo_seed_key varchar_pattern_ops);


--
-- Name: core_notificationlog_event_key_35e4da55; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX core_notificationlog_event_key_35e4da55 ON public.core_notificationlog USING btree (event_key);


--
-- Name: core_notificationlog_event_key_35e4da55_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX core_notificationlog_event_key_35e4da55_like ON public.core_notificationlog USING btree (event_key varchar_pattern_ops);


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
-- Name: fleet_car_demo_seed_key_3512f323_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX fleet_car_demo_seed_key_3512f323_like ON public.fleet_car USING btree (demo_seed_key varchar_pattern_ops);


--
-- Name: fleet_carbrand_name_1e311965_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX fleet_carbrand_name_1e311965_like ON public.fleet_carbrand USING btree (name varchar_pattern_ops);


--
-- Name: rental_overlap_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rental_overlap_idx ON public.rentals_rentalcontract USING btree (car_id, status, start_date, end_date);


--
-- Name: rentals_ren_expires_2a3b33_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rentals_ren_expires_2a3b33_idx ON public.rentals_rentalquote USING btree (expires_at_ts);


--
-- Name: rentals_ren_session_c0b9e7_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rentals_ren_session_c0b9e7_idx ON public.rentals_rentalquote USING btree (session_key, user_id, car_id, consumed);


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
-- Name: rentals_rentalcontract_demo_seed_key_b58b248f_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rentals_rentalcontract_demo_seed_key_b58b248f_like ON public.rentals_rentalcontract USING btree (demo_seed_key varchar_pattern_ops);


--
-- Name: rentals_rentalcontract_reviewed_by_id_aeb9db3c; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rentals_rentalcontract_reviewed_by_id_aeb9db3c ON public.rentals_rentalcontract USING btree (reviewed_by_id);


--
-- Name: rentals_rentalquote_car_id_e7f260ae; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rentals_rentalquote_car_id_e7f260ae ON public.rentals_rentalquote USING btree (car_id);


--
-- Name: rentals_rentalquote_flow_id_e9df3c80_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rentals_rentalquote_flow_id_e9df3c80_like ON public.rentals_rentalquote USING btree (flow_id varchar_pattern_ops);


--
-- Name: rentals_rentalquote_quote_id_e67a9888_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rentals_rentalquote_quote_id_e67a9888_like ON public.rentals_rentalquote USING btree (quote_id varchar_pattern_ops);


--
-- Name: rentals_rentalquote_session_key_bec5a899; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rentals_rentalquote_session_key_bec5a899 ON public.rentals_rentalquote USING btree (session_key);


--
-- Name: rentals_rentalquote_session_key_bec5a899_like; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rentals_rentalquote_session_key_bec5a899_like ON public.rentals_rentalquote USING btree (session_key varchar_pattern_ops);


--
-- Name: rentals_rentalquote_user_id_4b079883; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX rentals_rentalquote_user_id_4b079883 ON public.rentals_rentalquote USING btree (user_id);


--
-- Name: unique_notification_event_key; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX unique_notification_event_key ON public.core_notificationlog USING btree (event_key) WHERE (NOT ((event_key)::text = ''::text));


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
-- Name: rentals_rentalquote rentals_rentalquote_car_id_e7f260ae_fk_fleet_car_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rentals_rentalquote
    ADD CONSTRAINT rentals_rentalquote_car_id_e7f260ae_fk_fleet_car_id FOREIGN KEY (car_id) REFERENCES public.fleet_car(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: rentals_rentalquote rentals_rentalquote_user_id_4b079883_fk_accounts_customuser_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rentals_rentalquote
    ADD CONSTRAINT rentals_rentalquote_user_id_4b079883_fk_accounts_customuser_id FOREIGN KEY (user_id) REFERENCES public.accounts_customuser(id) DEFERRABLE INITIALLY DEFERRED;


--
-- PostgreSQL database dump complete
--

\unrestrict rFramNxWdYzRm8PRNIR3EnPWDbzUPg6m3SqjYMZrSsHzzd39iCN89EZCuYrfdpP

