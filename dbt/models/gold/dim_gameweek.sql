with gameweeks as (
    select * from {{ ref('stg_fpl_gameweeks') }}
),

final as (
    select
        gameweek_season_key as gameweek_key,
        season,
        gameweek_id,
        gameweek_name,
        deadline_at,
        is_finished,
        is_data_checked,
        is_previous,
        is_current,
        is_next,
        ingested_at
    from gameweeks
)

select * from final
