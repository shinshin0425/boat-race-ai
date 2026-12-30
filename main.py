name: Boat Race AI Test

on:
  workflow_dispatch:
    inputs:
      race_date:
        description: '開催日（YYYYMMDD・空欄なら当日）'
        required: false
        type: string

      stadium:
        description: '開催場'
        required: true
        default: '21'
        type: choice
        options:
          - '01'
          - '02'
          - '03'
          - '04'
          - '05'
          - '06'
          - '07'
          - '08'
          - '09'
          - '10'
          - '11'
          - '12'
          - '13'
          - '14'
          - '15'
          - '16'
          - '17'
          - '18'
          - '19'
          - '20'
          - '21'
          - '22'
          - '23'
          - '24'

      race_number:
        description: 'レース番号'
        required: true
        default: '1'
        type: choice
        options:
          - '1'
          - '2'
          - '3'
          - '4'
          - '5'
          - '6'
          - '7'
          - '8'
          - '9'
          - '10'
          - '11'
          - '12'

permissions:
  contents: write

concurrency:
  group: boat-race-archive-${{ github.ref }}
  cancel-in-progress: false

jobs:
  run-prediction:
    runs-on: ubuntu-latest

    steps:
      - name: Get source code
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Run prediction
        env:
          RACE_DATE: ${{ inputs.race_date }}
          STADIUM: ${{ inputs.stadium }}
          RACE_NUMBER: ${{ inputs.race_number }}
        run: python main.py

      - name: Archive race data V9.9
        run: python archive.py

      - name: Save prediction result
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: boat-race-data
          path: |
            prediction.json
            beforeinfo_debug.json
            result.json
            raceresult_debug.json
            archive_summary.json
          if-no-files-found: warn

      - name: Commit race database
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

          git add data/

          if git diff --cached --quiet; then
            echo "No database changes"
          else
            git commit -m "Archive boat race data"
            git push
          fi
