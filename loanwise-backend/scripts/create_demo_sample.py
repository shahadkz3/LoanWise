"""Export existing synthetic fixtures only; never reads historical applicant data."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    schema = json.loads((ROOT / 'docs/feature_schema.json').read_text())
    columns = [field['original_column'] for field in schema['features']]
    examples = [json.loads((ROOT / 'streamlit_app/artifacts' / name).read_text())
                for name in ('example_yes.json', 'example_no.json')]
    assert len(columns) == 20
    for example in examples:
        if set(example) - set(columns):
            raise ValueError('Unexpected demonstration fields')
    destination = ROOT / 'data/sample/synthetic_demonstration.csv'
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(examples)
    print('Wrote two synthetic examples with 20 predictor columns; no outcome labels.')


if __name__ == '__main__':
    main()
