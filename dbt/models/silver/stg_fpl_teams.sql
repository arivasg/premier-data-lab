with source as (
    select * from {{ source('bronze', 'fpl_teams') }}
),

deduped as (
    select *
    from source
    qualify row_number() over (
        partition by season, team_code
        order by ingested_at desc
    ) = 1
),

extracted as (
    select
        season,
        team_code,
        team_id,
        ingested_at,
        cast(get_json_object(payload, '$.pulse_id') as int) as pulse_id,
        get_json_object(payload, '$.name') as team_name,
        get_json_object(payload, '$.short_name') as team_short_name,
        cast(get_json_object(payload, '$.position') as int) as league_position,
        cast(get_json_object(payload, '$.strength_overall_home') as int)
            as strength_overall_home,
        cast(get_json_object(payload, '$.strength_overall_away') as int)
            as strength_overall_away,
        cast(get_json_object(payload, '$.unavailable') as boolean) as is_unavailable
    from deduped
),

final as (
    select
        season || '-' || cast(team_code as string) as team_season_key,
        season,
        team_code,
        team_id,
        pulse_id,
        ingested_at,
        team_name,
        team_short_name,
        league_position,
        strength_overall_home,
        strength_overall_away,
        is_unavailable
    from extracted
)

select * from final
