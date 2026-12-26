with teams as (
    select * from {{ ref('stg_fpl_teams') }}
),

final as (
    select
        team_season_key as team_key,
        season,
        team_code,
        team_id,
        team_name,
        team_short_name,
        league_position,
        strength_overall_home,
        strength_overall_away,
        is_unavailable,
        ingested_at
    from teams
)

select * from final
