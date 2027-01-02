"""Download a public school-year backup for the calendar. Run only for reviewed schools."""
import argparse
import calendar
from datetime import date
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import neis


def save(level, school_id, year, start_day=None, end_day=None):
    school = neis.checked_school(level, school_id, 1)
    start = date(year, 3, 1)
    end = date(year+1, 2, calendar.monthrange(year+1, 2)[1])
    raw = neis.fetch("SchoolSchedule", ATPT_OFCDC_SC_CODE=school["office"],
                     SD_SCHUL_CODE=school["code"], AA_FROM_YMD=start.strftime("%Y%m%d"),
                     AA_TO_YMD=end.strftime("%Y%m%d"))
    if not raw or neis._events(raw, 1, level)[1]:
        raise ValueError("No complete schedule to save")
    fields = ["AA_YMD", "EVENT_NM", "SBTR_DD_SC_NM", "LOAD_DTM", *neis.ALL_FLAGS[:neis.MAX_GRADE[level]]]
    # Exclude contact information and free-form event notes. Review titles before publishing.
    items = [[row.get(k) for k in fields] for row in raw]
    data = {"source":"SchoolSchedule", "school_id":school_id, "level":level,
            "year":year, "fetched":neis.now(), "fields":fields, "rows":items}
    path = neis.ROOT / "data" / "calendars" / f"{school_id}-{year}.json"
    path.parent.mkdir(exist_ok=True)
    if start_day or end_day:
        if not (start_day and end_day and start <= start_day <= end_day <= end):
            raise ValueError("Select a range in the specified school year")
        base = {"ATPT_OFCDC_SC_CODE":school["office"],"SD_SCHUL_CODE":school["code"]}
        classes, lessons = [], []
        for grade in range(1, neis.MAX_GRADE[level]+1):
            params = dict(base, GRADE=str(grade))
            classes += neis.fetch("classInfo", **params, AY=str(year))
            lessons += neis.fetch(neis.TIMETABLE[level], **params,
                TI_FROM_YMD=start_day.strftime("%Y%m%d"), TI_TO_YMD=end_day.strftime("%Y%m%d"))
        meals = neis.fetch("mealServiceDietInfo", **base,
            MLSV_FROM_YMD=start_day.strftime("%Y%m%d"), MLSV_TO_YMD=end_day.strftime("%Y%m%d"))
        def table(records, cols):
            fields = cols.split()
            return {"fields":fields, "rows":[[r.get(k) for k in fields] for r in records]}
        data.update(start=start_day.isoformat(), end=end_day.isoformat(),
                    classInfo=table(classes,"GRADE CLASS_NM DDDEP_NM DGHT_CRSE_SC_NM LOAD_DTM"),
                    timetable=table(lessons,"GRADE ALL_TI_YMD CLASS_NM PERIO ITRT_CNTNT SEM DDDEP_NM DGHT_CRSE_SC_NM LOAD_DTM"),
                    meals=table(meals,"MLSV_YMD MMEAL_SC_CODE DDISH_NM LOAD_DTM"))
        print(len(classes), "classes", len(lessons), "slots", len(meals), "meals")
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"))+"\n", encoding="utf8")
    print(school["name"], year, len(items), "rows")


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("level", choices=neis.LEVELS)
    args.add_argument("school_id")
    args.add_argument("year", type=int)
    args.add_argument("--start", type=date.fromisoformat)
    args.add_argument("--end", type=date.fromisoformat)
    params = args.parse_args()
    save(params.level, params.school_id, params.year, params.start, params.end)
