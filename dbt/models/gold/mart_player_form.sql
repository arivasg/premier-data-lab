{% set form_window = var('form_window_gameweeks', 5) %}
{% set min_minutes = var('per90_min_minutes', 180) %}

with roster as (
    select * from {{ ref('roster_players') }}
    where is_active
),

players as (
    select * from {{ ref('dim_player') }}
),

teams as (
    select * from {{ ref('dim_team') }}
),

facts as (
    select * from {{ ref('fct_player_gameweek') }}
),

bounds as (
    select
        season,
        max(gameweek_id) as max_gw
    from facts
    group by season
),

agg as (
    select
        f.season,
        f.player_key,

        -- season totals
        sum(f.minutes) as minutes_season,
        sum(f.starts) as starts_season,
        sum(f.goals) as goals_season,
        sum(f.assists) as assists_season,
        sum(f.goal_involvements) as involvements_season,
        sum(f.expected_goal_involvements) as xgi_season_raw,
        sum(f.clean_sheets) as clean_sheets_season,

        -- form window (last N completed gameweeks)
        sum(case
            when f.gameweek_id > b.max_gw - {{ form_window }}
                then f.minutes else 0
        end) as minutes_l5,
        sum(case
            when f.gameweek_id > b.max_gw - {{ form_window }}
                then f.starts else 0
        end) as starts_l5,
        sum(case
            when f.gameweek_id > b.max_gw - {{ form_window }}
                then f.goals else 0
        end) as goals_l5,
        sum(case
            when f.gameweek_id > b.max_gw - {{ form_window }}
                then f.assists else 0
        end) as assists_l5,
        sum(case
            when f.gameweek_id > b.max_gw - {{ form_window }}
                then f.goal_involvements else 0
        end) as involvements_l5,
        sum(case
            when f.gameweek_id > b.max_gw - {{ form_window }}
                then f.expected_goal_involvements else 0.0
        end) as xgi_l5_raw,
        sum(case
            when f.gameweek_id > b.max_gw - {{ form_window }}
                then f.clean_sheets else 0
        end) as clean_sheets_l5,
        sum(case
            when f.gameweek_id > b.max_gw - {{ form_window }}
                then f.saves else 0
        end) as saves_l5,
        sum(case
            when f.gameweek_id > b.max_gw - {{ form_window }}
                then coalesce(f.clearances_blocks_interceptions, 0)
                    + coalesce(f.recoveries, 0)
                    + coalesce(f.tackles, 0)
            else 0
        end) as defensive_actions_l5
    from facts f
    join bounds b
        on b.season = f.season
    group by f.season, f.player_key
),

next_fixture as (
    select
        fx.season,
        t.team_key,
        fx.kickoff_at,
        case
            when fx.home_team_key = t.team_key then away.team_short_name
            else home.team_short_name
        end as next_opponent,
        fx.home_team_key = t.team_key as next_is_home,
        case
            when fx.home_team_key = t.team_key then fx.fpl_home_difficulty
            else fx.fpl_away_difficulty
        end as fpl_next_difficulty
    from {{ ref('fct_fixture') }} fx
    join teams t
        on t.team_key in (fx.home_team_key, fx.away_team_key)
        and t.season = fx.season
    join teams home
        on home.team_key = fx.home_team_key
    join teams away
        on away.team_key = fx.away_team_key
    where not fx.is_finished
        and fx.kickoff_at is not null
    qualify row_number() over (
        partition by fx.season, t.team_key
        order by fx.kickoff_at, fx.fixture_code
    ) = 1
),

final as (
    select
        p.season,
        p.player_key,
        p.player_code,
        coalesce(r.web_name, p.web_name) as player_name,
        p.web_name,
        r.birth_country,
        coalesce(r.is_latino, false) as is_latino,
        coalesce(r.is_spanish, false) as is_spanish,
        p.position_name,
        t.team_name,
        t.team_short_name,
        b.max_gw as form_through_gw,

        -- availability
        p.status,
        p.news,
        p.chance_of_playing_next_round,

        -- form window (coalesce for players with no facts yet)
        coalesce(a.minutes_l5, 0) as minutes_l5,
        coalesce(a.starts_l5, 0) as starts_l5,
        coalesce(a.goals_l5, 0) as goals_l5,
        coalesce(a.assists_l5, 0) as assists_l5,
        coalesce(a.involvements_l5, 0) as involvements_l5,
        round(coalesce(a.xgi_l5_raw, 0.0), 2) as xgi_l5,
        coalesce(a.clean_sheets_l5, 0) as clean_sheets_l5,
        coalesce(a.saves_l5, 0) as saves_l5,
        coalesce(a.defensive_actions_l5, 0) as defensive_actions_l5,
        case
            when coalesce(a.minutes_l5, 0) >= {{ min_minutes }}
                then round(a.involvements_l5 * 90.0 / a.minutes_l5, 2)
        end as involvements_per90_l5,
        case
            when coalesce(a.minutes_l5, 0) >= {{ min_minutes }}
                then round(a.xgi_l5_raw * 90.0 / a.minutes_l5, 2)
        end as xgi_per90_l5,
        case
            when coalesce(a.minutes_l5, 0) >= {{ min_minutes }}
                then round(a.defensive_actions_l5 * 90.0 / a.minutes_l5, 2)
        end as defensive_actions_per90_l5,

        -- season context
        coalesce(a.minutes_season, 0) as minutes_season,
        coalesce(a.starts_season, 0) as starts_season,
        coalesce(a.goals_season, 0) as goals_season,
        coalesce(a.assists_season, 0) as assists_season,
        coalesce(a.involvements_season, 0) as involvements_season,
        round(coalesce(a.xgi_season_raw, 0.0), 2) as xgi_season,
        coalesce(a.clean_sheets_season, 0) as clean_sheets_season,

        -- next fixture (FPL difficulty rating included as context only)
        nf.next_opponent,
        nf.next_is_home,
        nf.kickoff_at as next_kickoff_at,
        nf.fpl_next_difficulty
    from players p
    left join roster r
        on r.player_code = p.player_code
    join teams t
        on t.team_key = p.team_key
    left join bounds b
        on b.season = p.season
    left join agg a
        on a.season = p.season
        and a.player_key = p.player_key
    left join next_fixture nf
        on nf.season = p.season
        and nf.team_key = p.team_key
)

select
    *,
    rank() over (
        partition by season
        order by involvements_l5 desc, xgi_l5 desc
    ) as league_involvements_rank,
    rank() over (
        partition by season
        order by xgi_l5 desc
    ) as league_xgi_rank,
    case
        when is_latino
            then rank() over (
                partition by season, is_latino
                order by involvements_l5 desc, xgi_l5 desc
            )
    end as latino_involvements_rank,
    case
        when is_latino
            then rank() over (
                partition by season, is_latino
                order by xgi_l5 desc
            )
    end as latino_xgi_rank,
    case
        when is_spanish
            then rank() over (
                partition by season, is_spanish
                order by involvements_l5 desc, xgi_l5 desc
            )
    end as spanish_involvements_rank,
    case
        when is_spanish
            then rank() over (
                partition by season, is_spanish
                order by xgi_l5 desc
            )
    end as spanish_xgi_rank
from final
