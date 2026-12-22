with source as (
    select * from {{ source('bronze', 'fpl_player_gameweek') }}
),

deduped as (
    select *
    from source
    qualify row_number() over (
        partition by season, gameweek_id, player_id
        order by ingested_at desc
    ) = 1
),

-- id<->code is stable within a season; map from any players snapshot so
-- players who leave mid-season do not orphan earlier gameweeks
player_map as (
    select distinct
        season,
        player_id,
        player_code
    from {{ source('bronze', 'fpl_players') }}
),

extracted as (
    select
        d.season,
        d.gameweek_id,
        d.player_id,
        m.player_code,
        d.ingested_at,
        cast(get_json_object(d.payload, '$.stats.minutes') as int) as minutes,
        cast(get_json_object(d.payload, '$.stats.starts') as int) as starts,
        cast(get_json_object(d.payload, '$.stats.goals_scored') as int) as goals,
        cast(get_json_object(d.payload, '$.stats.assists') as int) as assists,
        cast(get_json_object(d.payload, '$.stats.clean_sheets') as int) as clean_sheets,
        cast(get_json_object(d.payload, '$.stats.goals_conceded') as int) as goals_conceded,
        cast(get_json_object(d.payload, '$.stats.own_goals') as int) as own_goals,
        cast(get_json_object(d.payload, '$.stats.penalties_saved') as int) as penalties_saved,
        cast(get_json_object(d.payload, '$.stats.penalties_missed') as int) as penalties_missed,
        cast(get_json_object(d.payload, '$.stats.yellow_cards') as int) as yellow_cards,
        cast(get_json_object(d.payload, '$.stats.red_cards') as int) as red_cards,
        cast(get_json_object(d.payload, '$.stats.saves') as int) as saves,
        cast(get_json_object(d.payload, '$.stats.defensive_contribution') as int)
            as defensive_contribution,
        cast(get_json_object(d.payload, '$.stats.clearances_blocks_interceptions') as int)
            as clearances_blocks_interceptions,
        cast(get_json_object(d.payload, '$.stats.recoveries') as int) as recoveries,
        cast(get_json_object(d.payload, '$.stats.tackles') as int) as tackles,
        cast(get_json_object(d.payload, '$.stats.expected_goals') as double) as expected_goals,
        cast(get_json_object(d.payload, '$.stats.expected_assists') as double) as expected_assists,
        cast(get_json_object(d.payload, '$.stats.expected_goal_involvements') as double)
            as expected_goal_involvements,
        cast(get_json_object(d.payload, '$.stats.expected_goals_conceded') as double)
            as expected_goals_conceded
    from deduped d
    left join player_map m
        on m.season = d.season
        and m.player_id = d.player_id
),

final as (
    select
        -- keys & metadata
        season || '-' || cast(gameweek_id as string) || '-'
            || cast(player_code as string) as player_gameweek_key,
        season,
        gameweek_id,
        player_id,
        player_code,
        ingested_at,

        -- participation & attacking
        minutes,
        starts,
        goals,
        assists,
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
        expected_goals_conceded
    from extracted
)

select * from final
