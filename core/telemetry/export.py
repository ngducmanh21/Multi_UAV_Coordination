import csv


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=['run_id','uav_id','time_s','x','y','z','status'])
        writer.writeheader()
        writer.writerows(rows)
