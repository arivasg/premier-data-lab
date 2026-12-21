with source as (
    select * from {{ source('bronze', 'fpl_players') }}
),

deduped as (
    select *
    from source
    qualify row_number() over (
        partition by season, player_code
        order by ingested_at desc
    ) = 1
),

extracted as (
    select
        season,
        player_code,
        player_id,
        ingested_at,
        get_json_object(payload, '$.opta_code') as opta_code,
        get_json_object(payload, '$.first_name') as first_name,
        get_json_object(payload, '$.second_name') as second_name,
        get_json_object(payload, '$.web_name') as web_name,
        nullif(get_json_object(payload, '$.known_name'), '') as known_name,
        cast(get_json_object(payload, '$.team') as int) as team_id,
        cast(get_json_object(payload, '$.team_code') as int) as team_code,
        cast(get_json_object(payload, '$.element_type') as int) as position_id,
        get_json_object(payload, '$.status') as status,
        nullif(get_json_object(payload, '$.news'), '') as news,
        cast(get_json_object(payload, '$.news_added') as timestamp) as news_added_at,
        cast(get_json_object(payload, '$.chance_of_playing_next_round') as int)
            as chance_of_playing_next_round,
        cast(get_json_object(payload, '$.birth_date') as date) as birth_date,
        cast(get_json_object(payload, '$.team_join_date') as date) as team_join_date,
        cast(get_json_object(payload, '$.region') as int) as region_id,
        cast(get_json_object(payload, '$.minutes') as int) as minutes,
        cast(get_json_object(payload, '$.starts') as int) as starts,
        cast(get_json_object(payload, '$.goals_scored') as int) as goals,
        cast(get_json_object(payload, '$.assists') as int) as assists,
        cast(get_json_object(payload, '$.clean_sheets') as int) as clean_sheets,
        cast(get_json_object(payload, '$.goals_conceded') as int) as goals_conceded,
        cast(get_json_object(payload, '$.own_goals') as int) as own_goals,
        cast(get_json_object(payload, '$.saves') as int) as saves,
        cast(get_json_object(payload, '$.penalties_saved') as int) as penalties_saved,
        cast(get_json_object(payload, '$.penalties_missed') as int) as penalties_missed,
        cast(get_json_object(payload, '$.yellow_cards') as int) as yellow_cards,
        cast(get_json_object(payload, '$.red_cards') as int) as red_cards,
        cast(get_json_object(payload, '$.expected_goals') as double) as expected_goals,
        cast(get_json_object(payload, '$.expected_assists') as double) as expected_assists,
        cast(get_json_object(payload, '$.expected_goal_involvements') as double)
            as expected_goal_involvements,
        cast(get_json_object(payload, '$.expected_goals_conceded') as double)
            as expected_goals_conceded,
        cast(get_json_object(payload, '$.defensive_contribution') as int)
            as defensive_contribution,
        cast(get_json_object(payload, '$.clearances_blocks_interceptions') as int)
            as clearances_blocks_interceptions,
        cast(get_json_object(payload, '$.recoveries') as int) as recoveries,
        cast(get_json_object(payload, '$.tackles') as int) as tackles,
        cast(get_json_object(payload, '$.corners_and_indirect_freekicks_order') as int)
            as corners_and_indirect_freekicks_order,
        cast(get_json_object(payload, '$.direct_freekicks_order') as int)
            as direct_freekicks_order,
        cast(get_json_object(payload, '$.penalties_order') as int) as penalties_order
    from deduped
),

final as (
    select
        -- keys & metadata
        season || '-' || cast(player_code as string) as player_season_key,
        season,
        player_code,
        player_id,
        opta_code,
        ingested_at,

        -- identity
        first_name,
        second_name,
        web_name,
        known_name,
        birth_date,
        region_id,

        -- club & position
        team_id,
        team_code,
        team_join_date,
        position_id,
        case position_id
            when 1 then 'GK'
            when 2 then 'DEF'
            when 3 then 'MID'
            when 4 then 'FWD'
        end as position_name,

        -- availability
        status,
        news,
        news_added_at,
        chance_of_playing_next_round,

        -- season-to-date football stats
        minutes,
        starts,
        goals,
        assists,
        clean_sheets,
        goals_conceded,
        own_goals,
        saves,
        penalties_saved,
        penalties_missed,
        yellow_cards,
        red_cards,
        expected_goals,
        expected_assists,
        expected_goal_involvements,
        expected_goals_conceded,
        defensive_contribution,
        clearances_blocks_interceptions,
        recoveries,
        tackles,

        -- set-piece taker order
        corners_and_indirect_freekicks_order,
        direct_freekicks_order,
        penalties_order
    from extracted
)

select * from final
