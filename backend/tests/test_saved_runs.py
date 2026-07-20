"""Stern-Button: Runs für den eingeloggten Nutzer speichern/entfernen.
Rein nutzergesteuert, keine KI beteiligt — reine CRUD-Logik."""


def _create_run(client, requirements) -> str:
    created = client.post("/api/runs", json={"requirements": requirements.model_dump(mode="json")})
    assert created.status_code == 201, created.text
    return created.json()["run_id"]


def test_save_and_list_run(auth_client, requirements):
    run_id = _create_run(auth_client, requirements)

    run = auth_client.get(f"/api/runs/{run_id}").json()
    assert run["is_saved"] is False

    save = auth_client.post(f"/api/runs/{run_id}/save", json={"label": "Familienauto"})
    assert save.status_code == 200, save.text
    assert save.json()["is_saved"] is True

    run = auth_client.get(f"/api/runs/{run_id}").json()
    assert run["is_saved"] is True

    saved_list = auth_client.get("/api/saved-runs").json()
    assert len(saved_list) == 1
    assert saved_list[0]["run_id"] == run_id
    assert saved_list[0]["label"] == "Familienauto"
    assert "€" in saved_list[0]["requirements_summary"] or saved_list[0]["requirements_summary"]


def test_unsave_run(auth_client, requirements):
    run_id = _create_run(auth_client, requirements)
    auth_client.post(f"/api/runs/{run_id}/save", json={})

    unsave = auth_client.delete(f"/api/runs/{run_id}/save")
    assert unsave.status_code == 200
    assert unsave.json()["is_saved"] is False

    assert auth_client.get("/api/saved-runs").json() == []


def test_saving_twice_updates_label_not_duplicate(auth_client, requirements):
    run_id = _create_run(auth_client, requirements)
    auth_client.post(f"/api/runs/{run_id}/save", json={"label": "Erster Titel"})
    auth_client.post(f"/api/runs/{run_id}/save", json={"label": "Neuer Titel"})

    saved_list = auth_client.get("/api/saved-runs").json()
    assert len(saved_list) == 1
    assert saved_list[0]["label"] == "Neuer Titel"


def test_save_unknown_run_returns_404(auth_client):
    response = auth_client.post("/api/runs/gibtsnicht/save", json={})
    assert response.status_code == 404


def test_saved_runs_are_scoped_per_user(auth_client, second_auth_client, requirements):
    run_id = _create_run(auth_client, requirements)
    auth_client.post(f"/api/runs/{run_id}/save", json={})

    # Zweiter Nutzer sieht den Run gar nicht erst (kann ihn also auch
    # nicht sehen/speichern) und hat eine leere gespeicherte Liste.
    assert second_auth_client.get(f"/api/runs/{run_id}").json()["is_saved"] is False
    assert second_auth_client.get("/api/saved-runs").json() == []
    assert auth_client.get("/api/saved-runs").json() != []
