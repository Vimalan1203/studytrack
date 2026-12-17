from typing import List, Union

SUPPORTED_SORT_FIELDS = ("age", "name")


def insertion_sort_by_field(students: List[dict], field: str) -> List[dict]:
    """Sort `students` in place, ascending, by `field` using hand-written Insertion Sort."""
    if field not in SUPPORTED_SORT_FIELDS:
        raise ValueError(f"unsupported sort field: {field}")

    for i in range(1, len(students)):
        key = students[i]
        key_value = key[field]
        j = i - 1
        while j >= 0 and students[j][field] > key_value:
            students[j + 1] = students[j]
            j -= 1
        students[j + 1] = key
    return students


def binary_search_by_name(
    sorted_by_name_list: List[dict], name: str
) -> Union[dict, int]:
    """Iterative, case-insensitive binary search.

    The list must already be sorted by name.casefold().
    """
    target = name.strip().casefold()
    low = 0
    high = len(sorted_by_name_list) - 1
    while low <= high:
        mid = low + (high - low) // 2
        candidate = sorted_by_name_list[mid]["name"].casefold()
        if candidate == target:
            return sorted_by_name_list[mid]
        if candidate < target:
            low = mid + 1
        else:
            high = mid - 1
    return -1


def format_roster_report(students: List[dict]) -> str:
    lines = []
    for student in students:
        lines.append(f"[Age {student['age']}] {student['name']} <{student['email']}>")
    return "\n".join(lines)


def count_students_meeting_min_age(students: List[dict], min_age: int) -> int:
    matching = 0
    for student in students:
        if student["age"] >= min_age:
            matching += 1
    return matching
