# Group Optimizer

Assigns students into balanced groups using simulated annealing. Reads survey data from an Excel file and produces groups that maximize:

- **Programme diversity** -- mixing Computer Science, Software Engineering, and IT students
- **Partner preferences** -- honoring mutual and one-way partner requests
- **Comfort level balance** -- distributing students by self-reported comfort with course material
- **Interest alignment** -- grouping students with overlapping subject interests

## Usage

```bash
source .venv/bin/activate
python group_optimizer.py
```

## Input

`group_responses.xlsx` with columns: student name, programme, partner preferences, comfort level, and subject interest.

## Scoring

Each group is scored out of 10 across four dimensions:

| Component  | Max Score |
|------------|-----------|
| Programme  | 5.0       |
| Preference | 1.5       |
| Comfort    | 2.0       |
| Interest   | 1.5       |

## Current Baseline

The current best result is saved in `result_1.txt` with an average group score of **7.33/10**. Any new grouping configuration must exceed this average to be considered an improvement.
