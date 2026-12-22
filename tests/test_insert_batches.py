from _fpl_common import insert_batches, payload_and_hash


class FakeCursor:
    def __init__(self):
        self.calls = []  # (sql, params)

    def execute(self, sql, params):
        self.calls.append((sql, params))


def rows(n, fill="x"):
    return [(i, fill) for i in range(n)]


def test_empty_rows_no_calls():
    cur = FakeCursor()
    insert_batches(cur, "t", [])
    assert cur.calls == []


def test_single_batch_under_limits():
    cur = FakeCursor()
    insert_batches(cur, "t", rows(3))
    assert len(cur.calls) == 1
    sql, params = cur.calls[0]
    assert sql == "INSERT INTO t VALUES (?, ?), (?, ?), (?, ?)"
    assert params == [0, "x", 1, "x", 2, "x"]


def test_flushes_at_batch_size():
    cur = FakeCursor()
    insert_batches(cur, "t", rows(5), batch_size=2)
    assert [len(p) // 2 for _, p in cur.calls] == [2, 2, 1]


def test_flushes_on_char_budget():
    # each row ~101 chars; budget 250 fits 2 rows, third flushes
    cur = FakeCursor()
    insert_batches(
        cur,
        "t",
        rows(5, fill="x" * 100),
        batch_size=500,
        max_batch_chars=250,
    )
    assert [len(p) // 2 for _, p in cur.calls] == [2, 2, 1]


def test_oversized_single_row_still_inserted_alone():
    # a row bigger than the whole budget must not deadlock or drop:
    # it goes in its own batch (Databricks may reject, but we try)
    cur = FakeCursor()
    insert_batches(cur, "t", [("x" * 1000,), ("y",)], max_batch_chars=100)
    assert [len(p) for _, p in cur.calls] == [1, 1]


def test_none_values_do_not_crash_char_count():
    cur = FakeCursor()
    insert_batches(cur, "t", [(1, None), (2, None)])
    assert len(cur.calls) == 1


def test_payload_hash_key_order_independent():
    _, h1 = payload_and_hash({"a": 1, "b": 2})
    _, h2 = payload_and_hash({"b": 2, "a": 1})
    assert h1 == h2
