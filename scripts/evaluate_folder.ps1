# Score a folder of your own files inside the model worker. See scripts/evaluate_folder.py.
param([string]$Folder = "eval_data")

$root = Split-Path $PSScriptRoot -Parent
$data = (Resolve-Path $Folder -ErrorAction Stop).Path
docker compose --project-directory $root `
    -f "$root\docker-compose.yml" -f "$root\docker-compose.models.yml" `
    run --rm --no-deps -v "${data}:/eval:ro" -v "$root\scripts:/scripts:ro" -e PYTHONPATH=/srv/backend:/srv `
    worker-heavy python /scripts/evaluate_folder.py /eval
