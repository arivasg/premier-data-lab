with source as (
    select * from {{ source('bronze', 'fpl_gameweeks') }}
),

deduped as (
    select *
    from source
    qualify row_number() over (
        partition by season, gameweek_id
        order by ingested_at desc
    ) = 1
),

extracted as (
    select
        season,
        gameweek_id,
        ingested_at,
        get_json_object(payload, '$.name') as gameweek_name,
        cast(get_json_object(payload, '$.deadline_time') as timestamp) as deadline_at,
        cast(get_json_object(payload, '$.finished') as boolean) as is_finished,
        cast(get_json_object(payload, '$.data_checked') as boolean) as is_data_checked,
        cast(get_json_object(payload, '$.is_previous') as boolean) as is_previous,
        cast(get_json_object(payload, '$.is_current') as boolean) as is_current,
        cast(get_json_object(payload, '$.is_next') as boolean) as is_next,
        cast(get_json_object(payload, '$.released') as boolean) as is_released
    from deduped
),

final as (
    select
        season || '-' || cast(gameweek_id as string) as gameweek_season_key,
        season,
        gameweek_id,
        ingested_at,
        gameweek_name,
        deadline_at,
        is_finished,
        is_data_checked,
        is_previous,
        is_current,
        is_next,
        is_released
    from extracted
)

select * from final
