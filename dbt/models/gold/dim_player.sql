with players as (
    select * from {{ ref('stg_fpl_players') }}
),

final as (
    select
        -- keys
        player_season_key as player_key,
        season,
        player_code,
        player_id,
        opta_code,

        -- identity
        first_name,
        second_name,
        web_name,
        known_name,
        birth_date,
        region_id,

        -- club & position
        season || '-' || cast(team_code as string) as team_key,
        team_code,
        team_join_date,
        position_id,
        position_name,

        -- availability
        status,
        news,
        news_added_at,
        chance_of_playing_next_round,

        -- set-piece taker order
        corners_and_indirect_freekicks_order,
        direct_freekicks_order,
        penalties_order,

        -- metadata
        ingested_at
    from players
)

select * from final
