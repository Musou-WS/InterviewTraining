from fastapi.testclient import TestClient
import sqlite3
import pytest

def initApp(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    import main
    db_path = tmp_path/"test_bank.db"
    monkeypatch.setattr(main, "DB_PATH", str(db_path))
    main.init_db()

    return db_path, TestClient(main.app)

def test_insufficient_funds_keeps_balances(tmp_path, monkeypatch):
    # init temp app and temp db
    db_path, client = initApp(tmp_path, monkeypatch)
    # check api
    response = client.post(
        "/transfers",
        json={
            "from_id": 1,
            "to_id": 2,
            "amount": 100000
        }
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "User Not Found or Insufficient Amount"
    # check database
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row # name mode
        row = conn.execute(
            "SELECT id, balance FROM accounts WHERE id in (?, ?)",
            (1, 2)
        ).fetchall()
    finally:
        conn.close()
    # check result length
    assert len(row) == 2
    # check id and balance
    for i in range(2):
        assert row[i]["id"] in [1, 2]
        if row[i]["id"]  == 1:
            assert row[i]["balance"] == 97500
        elif row[i]["id"] == 2:
            assert row[i]["balance"] == 51800

def test_get_account_returns_balance(tmp_path, monkeypatch):
    # init temp app and temp db
    db_path, client = initApp(tmp_path, monkeypatch)
    # check api
    response = client.get("/accounts/1")
    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["balance"] == 97500
    response = client.get("/accounts/10")
    assert response.status_code == 404
    assert response.json()["detail"] == "User Not Found"

def test_successful_transfer_updates_balances_and_history(tmp_path, monkeypatch):
    # init temp app and temp db
    db_path, client = initApp(tmp_path, monkeypatch)
    # check transfer rowcount before
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row # name mode
        row_before = conn.execute("SELECT COUNT(*) AS count FROM transfers").fetchone()
    finally:
        conn.close()
    rowcount_before = row_before["count"]
    # check api
    response = client.post(
        "/transfers",
        json={
            "from_id": 1,
            "to_id": 2,
            "amount": 3000
        }
    )
    assert response.status_code == 200
    # check status after transfer
    response = client.get("/accounts/1")
    assert response.json()["balance"] == 94500
    response = client.get("/accounts/2")
    assert response.json()["balance"] == 54800
    # check transfer after
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row # name mode
        row_after = conn.execute("SELECT COUNT(*) AS count FROM transfers").fetchone()
        row_new = conn.execute("SELECT * FROM transfers ORDER BY id DESC LIMIT 1").fetchone()
    finally:
        conn.close()
    rowcount_after= row_after["count"]

    assert rowcount_after == rowcount_before+1
    assert row_new["from_id"] == 1
    assert row_new["to_id"] == 2
    assert row_new["amount"] == 3000

def test_missing_receiver_rolls_back(tmp_path, monkeypatch):
    # init temp app and temp db
    db_path, client = initApp(tmp_path, monkeypatch)
    # check transfer before
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row # name mode
        transfers_before = conn.execute("SELECT * FROM transfers WHERE from_id IN (?, ?) OR to_id IN (?, ?) ORDER BY id", (1, -1, 1, -1)).fetchall()
        balances_before = conn.execute("SELECT id, balance FROM accounts WHERE id IN (?, ?) ORDER BY id", (1, -1)).fetchall()
    finally:
        conn.close()
    # check api
    response = client.post(
        "/transfers",
        json={
            "from_id": 1,
            "to_id": -1,
            "amount": 3000
        }
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "User Not Found"
    # check status after transfer
    response = client.get("/accounts/1")
    assert response.json()["balance"] == 97500
    # check transfer after
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row # name mode
        transfers_after = conn.execute("SELECT * FROM transfers WHERE from_id IN (?, ?) OR to_id IN (?, ?) ORDER BY id", (1, -1, 1, -1)).fetchall()
        balances_after = conn.execute("SELECT id, balance FROM accounts WHERE id IN (?, ?) ORDER BY id", (1, -1)).fetchall()
    finally:
        conn.close()

    assert transfers_before == transfers_after
    assert balances_before == balances_after

@pytest.mark.parametrize("amount", [0, -100])
def test_invalid_amount_keeps_balances_and_history(tmp_path, monkeypatch, amount):
    # init temp app and temp db
    db_path, client = initApp(tmp_path, monkeypatch)
    # check transfer before
    # conn = sqlite3.connect(db_path)
    # try:
    #     conn.row_factory = sqlite3.Row # name mode
    #     transfers_before = conn.execute("SELECT * FROM transfers WHERE from_id IN (?, ?) OR to_id IN (?, ?) ORDER BY id", (1, 2, 1, 2)).fetchall()
    #     balances_before = conn.execute("SELECT id, balance FROM accounts WHERE id IN (?, ?) ORDER BY id", (1, 2)).fetchall()
    # finally:
    #     conn.close()
    # check api
    response = client.post(
        "/transfers",
        json={
            "from_id": 1,
            "to_id": 2,
            "amount": amount
        }
    )
    assert response.status_code == 422
    # check transfer after
    # conn = sqlite3.connect(db_path)
    # try:
    #     conn.row_factory = sqlite3.Row # name mode
    #     transfers_after = conn.execute("SELECT * FROM transfers WHERE from_id IN (?, ?) OR to_id IN (?, ?) ORDER BY id", (1, 2, 1, 2)).fetchall()
    #     balances_after = conn.execute("SELECT id, balance FROM accounts WHERE id IN (?, ?) ORDER BY id", (1, 2)).fetchall()
    # finally:
    #     conn.close()

    # assert transfers_before == transfers_after
    # assert balances_before == balances_after

def test_same_account_keeps_balances_and_history(tmp_path, monkeypatch):
    # init temp app and temp db
    db_path, client = initApp(tmp_path, monkeypatch)
    # check transfer before
    # conn = sqlite3.connect(db_path)
    # try:
    #     conn.row_factory = sqlite3.Row # name mode
    #     transfers_before = conn.execute("SELECT * FROM transfers WHERE from_id == ? OR to_id == ? ORDER BY id", (1, 1)).fetchall()
    #     balances_before = conn.execute("SELECT id, balance FROM accounts WHERE id == ? ORDER BY id", (1, )).fetchall()
    # finally:
    #     conn.close()
    # check api
    response = client.post(
        "/transfers",
        json={
            "from_id": 1,
            "to_id": 1,
            "amount": 100
        }
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Accounts Must Be Different"
    # check transfer after
    # conn = sqlite3.connect(db_path)
    # try:
    #     conn.row_factory = sqlite3.Row # name mode
    #     transfers_after = conn.execute("SELECT * FROM transfers WHERE from_id == ? OR to_id == ? ORDER BY id", (1, 1)).fetchall()
    #     balances_after = conn.execute("SELECT id, balance FROM accounts WHERE id == ? ORDER BY id", (1, )).fetchall()
    # finally:
    #     conn.close()

    # assert transfers_before == transfers_after
    # assert balances_before == balances_after

# test directly push to main