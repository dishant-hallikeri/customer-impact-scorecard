SURVEY_QUERY = """
WITH raw_data AS (
    SELECT
        PARSE_JSON(ANSWERS) AS answers_json,
        PARSE_JSON(PROPERTIES) AS props
    FROM misc.public.hevo_api
),
survey_base AS (
    SELECT
        props:"bookingId"::string AS booking_id,
        props:"route id"::string AS route_id,
        props:"tripId"::string AS trip_id,
        answers_json
    FROM raw_data
    WHERE trip_id IS NOT NULL
),
filtered_surveys AS (
    SELECT
        sb.*,
        DATE(DATEADD(MS, t.trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN') AS trip_date,
        TO_CHAR(DATEADD(MS, t.trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN', 'HH24:MI') AS trip_slot,
        TO_CHAR(DATEADD(MS, t.trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN', 'Dy') AS day_of_week,
        CASE WHEN TO_CHAR(DATEADD(MS, t.trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN', 'Dy') IN ('Sat', 'Sun') THEN 'Weekend' ELSE 'Weekday' END AS day_type,
        EXTRACT(HOUR FROM DATEADD(MS, t.trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN') AS hour,
        CASE WHEN EXTRACT(HOUR FROM DATEADD(MS, t.trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN') < 12 THEN 'Morning'
             WHEN EXTRACT(HOUR FROM DATEADD(MS, t.trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN') < 17 THEN 'Afternoon'
             ELSE 'Evening'
        END AS time_of_day,
        wi.VEHICLE_NO AS vehicle_no,
        wi.DRIVER_NAME AS driver_name
    FROM survey_base sb
    JOIN tms.public.trips t ON sb.trip_id = t.trip_id
    LEFT JOIN tms.public.WAYBILL_INFO wi ON wi.TRIP_ID = sb.trip_id
    WHERE DATE(DATEADD(MS, t.trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN')
        BETWEEN %(start_date)s AND %(end_date)s
),
flattened AS (
    SELECT
        fs.booking_id,
        fs.route_id,
        fs.trip_id,
        q.value:QuestionID::string AS question_id,
        a.value::string AS answer_id,
        fs.trip_date,
        fs.trip_slot,
        fs.day_of_week,
        fs.day_type,
        fs.hour,
        fs.time_of_day,
        fs.vehicle_no,
        fs.driver_name
    FROM filtered_surveys fs,
        LATERAL FLATTEN(input => fs.answers_json) q,
        LATERAL FLATTEN(input => q.value:Answers) a
),
question_map AS (
    SELECT * FROM (VALUES
        ('63135c539c061a79acffdf6e', 'rating'),
        ('6879d9e180aa06e17ec9c467', 'rating'),
        ('687a02f3b731896eb67ead99', 'driver_rating'),
        ('63135c729c061a79acffdf74', 'category'),
        ('6879da2680aa06e17ec9c46d', 'category'),
        ('64d5b7b880578c6430d22efe', 'sub_tracking'),
        ('6879dac9b731896eb67eab16', 'sub_tracking'),
        ('64d8965f484b7a0cc5d969bc', 'sub_route'),
        ('6879db15b731896eb67eab1c', 'sub_route'),
        ('64d89702c9f909b46e902dba', 'sub_timeliness'),
        ('6879db5d96fa09836810af9a', 'sub_timeliness'),
        ('64d8979ac9f909b46e902e0a', 'sub_comfort'),
        ('6879dc2fb731896eb67eab22', 'sub_comfort'),
        ('671890acb1fe096ee7c1bf2e', 'sub_driver'),
        ('6879d9bd96fa09836810af93', 'sub_driver'),
        ('64d8980cc9f909b46e902e42', 'tell_us_more'),
        ('6879dc8e96fa09836810afa0', 'tell_us_more')
    ) AS t(question_id, question_key)
),
option_map AS (
    SELECT * FROM (VALUES
        ('64d4e8ddfd648299c7b9cf26', 'Tracking and Ride Booking'),
        ('64d4e8e1fd648299c7b9cf27', 'Route and Stops'),
        ('64d4e8e5fd648299c7b9cf28', 'Timeliness and Scheduling'),
        ('64d4e8edfd648299c7b9cf29', 'Comfort and Cleanliness'),
        ('64e1239b41725dd37c83c924', 'Driver Behaviour and Safety'),
        ('67188f982e67f60bcddaa276', 'Others'),
        ('6879da2680aa06e17ec9c46e', 'Tracking and Ride Booking'),
        ('6879da2680aa06e17ec9c46f', 'Route and Stops'),
        ('6879da2680aa06e17ec9c470', 'Timeliness and Scheduling'),
        ('6879da2680aa06e17ec9c471', 'Comfort and Cleanliness'),
        ('6879da65cc05ab9aa92bb90a', 'Others'),
        ('64d895c705d6d3df068ab03a', 'Bus Tracking Issues'),
        ('64d895d905d6d3df068ab03b', 'Inaccurate ETA'),
        ('64e48c272364f983147f54d3', 'Unresponsive Customer Care'),
        ('64e48c332364f983147f54d4', 'Ticket Validation Issues'),
        ('6879dac9b731896eb67eab17', 'Bus Tracking Issues'),
        ('6879dac9b731896eb67eab18', 'Inaccurate ETA'),
        ('6879dac9b731896eb67eab19', 'Unresponsive Customer Care'),
        ('6879dac9b731896eb67eab1a', 'Ticket Validation Issues'),
        ('64d8965f484b7a0cc5d969bd', 'Inconvenient Pickup and Drop Points'),
        ('64d8965f484b7a0cc5d969be', 'Inaccessible Bus Stops'),
        ('64d8965f484b7a0cc5d969bf', 'Improvement Needed in Routes'),
        ('6879db15b731896eb67eab1d', 'Inconvenient Pickup and Drop Points'),
        ('6879db15b731896eb67eab1e', 'Inaccessible Bus Stops'),
        ('6879db15b731896eb67eab1f', 'Improvement Needed in Routes'),
        ('64d89702c9f909b46e902dbb', 'Bus Arrived Late'),
        ('64d89702c9f909b46e902dbc', 'Bus Departed Early'),
        ('64d89702c9f909b46e902dbe', 'Rescheduling Issues'),
        ('64e48bb72364f983147f54d2', 'Longer Actual Travel Time than Estimated'),
        ('6879db5d96fa09836810af9b', 'Bus Arrived Late'),
        ('6879db5d96fa09836810af9c', 'Bus Departed Early'),
        ('6879db5d96fa09836810af9d', 'Rescheduling Issues'),
        ('6879db5d96fa09836810af9e', 'Longer Actual Travel Time than Estimated'),
        ('64d8979ac9f909b46e902e0b', 'Uncomfortable Seats'),
        ('64d8979ac9f909b46e902e0c', 'Noise in the Bus'),
        ('64d8979ac9f909b46e902e0d', 'Hygiene Issues'),
        ('64d8979ac9f909b46e902e0e', 'Undercooling'),
        ('64d8979ac9f909b46e902e0f', 'Overcooling'),
        ('64d897e505d6d3df068ab03d', 'AC not working'),
        ('6879dc2fb731896eb67eab23', 'Uncomfortable Seats'),
        ('6879dc2fb731896eb67eab24', 'Noise in the Bus'),
        ('6879dc2fb731896eb67eab25', 'Hygiene Issues'),
        ('6879dc2fb731896eb67eab26', 'Undercooling'),
        ('6879dc2fb731896eb67eab27', 'Overcooling'),
        ('6879dc6ccc05ab9aa92bb90c', 'AC not working'),
        ('671890acb1fe096ee7c1bf2f', 'Driver did not stop at pickup point'),
        ('671890acb1fe096ee7c1bf30', 'Driver did not stop at drop point'),
        ('671890acb1fe096ee7c1bf31', 'Rude or Abusive Behaviour'),
        ('671890acb1fe096ee7c1bf32', 'Traffic Rule Violations'),
        ('671890acb1fe096ee7c1bf33', 'Rash Driving'),
        ('671891e22e67f60bcddaa277', 'Phone Use While Driving'),
        ('671891eb2e67f60bcddaa278', 'Slow Driving'),
        ('6879d9bd96fa09836810af94', 'Driver did not stop at pickup point'),
        ('6879d9bd96fa09836810af95', 'Driver did not stop at drop point'),
        ('6879d9bd96fa09836810af96', 'Rude or Abusive Behaviour'),
        ('6879d9bd96fa09836810af97', 'Traffic Rule Violations'),
        ('6879d9bd96fa09836810af98', 'Rash Driving'),
        ('6879dcffcc05ab9aa92bb90d', 'Phone Use While Driving'),
        ('6879dd03cc05ab9aa92bb90e', 'Slow Driving')
    ) AS t(answer_id, answer_text)
)
SELECT
    f.booking_id,
    f.route_id,
    f.trip_id,
    qm.question_key,
    COALESCE(om.answer_text, f.answer_id) AS answer_value,
    rt.user_id,
    f.trip_date,
    f.trip_slot,
    f.day_of_week,
    f.day_type,
    f.hour,
    f.time_of_day,
    f.vehicle_no,
    f.driver_name,
    fs.STOP_NAME AS from_stop_name,
    ts.STOP_NAME AS to_stop_name
FROM flattened f
JOIN question_map qm ON f.question_id = qm.question_id
LEFT JOIN option_map om ON f.answer_id = om.answer_id
LEFT JOIN (
    SELECT DISTINCT
        rt.booking_id,
        rt.user_id,
        rt.from_stop_id,
        rt.to_stop_id
    FROM mticketing.public.reserved_ticket rt
) rt ON f.booking_id = rt.booking_id
LEFT JOIN (
    SELECT STOP_ID, STOP_NAME, ROUTE_ID
    FROM (
        SELECT STOP_ID, STOP_NAME, ROUTE_ID,
            ROW_NUMBER() OVER (PARTITION BY ROUTE_ID, STOP_ID ORDER BY audited_at DESC) AS rn
        FROM analytics.public.routes_stop_details_audit
    ) sub WHERE rn = 1
) fs ON fs.ROUTE_ID = f.route_id AND fs.STOP_ID = rt.from_stop_id
LEFT JOIN (
    SELECT STOP_ID, STOP_NAME, ROUTE_ID
    FROM (
        SELECT STOP_ID, STOP_NAME, ROUTE_ID,
            ROW_NUMBER() OVER (PARTITION BY ROUTE_ID, STOP_ID ORDER BY audited_at DESC) AS rn
        FROM analytics.public.routes_stop_details_audit
    ) sub WHERE rn = 1
) ts ON ts.ROUTE_ID = f.route_id AND ts.STOP_ID = rt.to_stop_id
"""
