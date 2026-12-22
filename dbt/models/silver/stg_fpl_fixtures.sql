with source as (
    select * from {{ source('bronze', 'fpl_fixtures') }}
),

deduped as (
    select *
    from source
    qualify row_number() over (
        partition by season, fixture_code
        order by ingested_at desc
    ) = 1
),

extracted as (
    select
        season,
        fixture_code,
        fixture_id,
        gameweek_id,
        ingested_at,
        cast(get_json_object(payload, '$.kickoff_time') as timestamp) as kickoff_at,
        cast(get_json_object(payload, '$.team_h') as int) as home_team_id,
        cast(get_json_object(payload, '$.team_a') as int) as away_team_id,
        cast(get_json_object(payload, '$.team_h_score') as int) as home_score,
        cast(get_json_object(payload, '$.team_a_score') as int) as away_score,
        cast(get_json_object(payload, '$.started') as boolean) as is_started,
        cast(get_json_object(payload, '$.finished') as boolean) as is_finished,
        cast(get_json_object(payload, '$.finished_provisional') as boolean)
            as is_finished_provisional,
        cast(get_json_object(payload, '$.team_h_difficulty') as int)
            as fpl_home_difficulty,
        cast(get_json_object(payload, '$.team_a_difficulty') as int)
            as fpl_away_difficulty
    from deduped
),

final as (
    select
        -- keys & metadata
        season || '-' || cast(fixture_code as string) as fixture_season_key,
        season,
        fixture_code,
        fixture_id,
        ingested_at,

        -- schedule & teams
        gameweek_id,
        kickoff_at,
        home_team_id,
        away_team_id,

        -- result & status
        home_score,
        away_score,
        is_started,
        is_finished,
        is_finished_provisional,

        -- fixture context (FPL difficulty ratings)
        fpl_home_difficulty,
        fpl_away_difficulty
    from extracted
)

select * from final
