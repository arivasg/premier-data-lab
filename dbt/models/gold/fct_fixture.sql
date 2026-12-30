with fixtures as (
    select * from {{ ref('stg_fpl_fixtures') }}
),

teams as (
    select * from {{ ref('dim_team') }}
),

final as (
    select
        -- keys
        f.fixture_season_key as fixture_key,
        f.season,
        case
            when f.gameweek_id is not null
                then f.season || '-' || cast(f.gameweek_id as string)
        end as gameweek_key,
        f.gameweek_id,
        f.fixture_code,

        -- schedule & teams
        f.kickoff_at,
        home.team_key as home_team_key,
        away.team_key as away_team_key,

        -- result & status
        f.home_score,
        f.away_score,
        f.is_started,
        f.is_finished,
        f.is_finished_provisional,

        -- fixture context (FPL difficulty ratings)
        f.fpl_home_difficulty,
        f.fpl_away_difficulty,

        -- metadata
        f.ingested_at
    from fixtures f
    left join teams home
        on home.season = f.season
        and home.team_id = f.home_team_id
    left join teams away
        on away.season = f.season
        and away.team_id = f.away_team_id
)

select * from final
