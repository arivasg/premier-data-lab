with player_gameweeks as (
    select * from {{ ref('stg_fpl_player_gameweek') }}
),

final as (
    select
        -- keys
        player_gameweek_key,
        season,
        season || '-' || cast(player_code as string) as player_key,
        season || '-' || cast(gameweek_id as string) as gameweek_key,
        player_code,
        gameweek_id,

        -- participation & attacking
        minutes,
        starts,
        goals,
        assists,
        goals + assists as goal_involvements,
        penalties_missed,

        -- defending & goalkeeping
        clean_sheets,
        goals_conceded,
        own_goals,
        saves,
        penalties_saved,
        defensive_contribution,
        clearances_blocks_interceptions,
        recoveries,
        tackles,

        -- discipline
        yellow_cards,
        red_cards,

        -- expected metrics
        expected_goals,
        expected_assists,
        expected_goal_involvements,
        expected_goals_conceded,

        -- metadata
        ingested_at
    from player_gameweeks
)

select * from final
