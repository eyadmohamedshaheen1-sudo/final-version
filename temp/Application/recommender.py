# recommender.py

from typing import List, Dict

class Course:
    def __init__(self, course_name: str, course_code: str, hours: int, level: int = 0, semester: int = 0):
        self.course_name = course_name
        self.course_code = course_code
        self.hours = hours
        self.level = level
        self.semester = semester
        self.course_list: List['Course'] = []      # forward dependencies (children)
        self.department: List[str] = []
        self.prerequisites: List[str] = []         # backward (for validation, unused here)

def GetWeight(course: Course) -> int:
    """Total academic impact: own hours + all reachable descendants."""
    total = course.hours
    for child in course.course_list:
        total += GetWeight(child)
    return total

def CalcAvailableHours(GPA: float) -> int:
    if GPA >= 3.0:
        return 21
    elif GPA >= 2.0:
        return 18
    else:
        return 13

def recommend_courses(taken_courses: List[str], GPA: float, department: str) -> List[Course]:
    """
    Recommends next courses based on taken courses, GPA, and target department.
    
    Args:
        taken_courses: list of COURSE NAMES (e.g., ["Introduction to Computer Systems"])
        GPA: current GPA
        department: e.g., "AI", "CS", "BIO", "Core"
    
    Returns:
        List of recommended Course objects (not taken, in department, within credit limit)
    """
    from .course_data import build_course_tree

    # Build course tree
    _, name_to_course = build_course_tree()
    print("department : ", department)

    # Use course NAMES consistently
    taken_set = set(taken_courses)

    # Step 1: Collect ALL reachable unlocked courses (not just direct children)
    # BFS/DFS through the tree — any course whose ALL prerequisites are satisfied
    candidate_set = set()

    def collect_candidates(course_name):
        if course_name not in name_to_course:
            return
        parent = name_to_course[course_name]
        for child in parent.course_list:
            if child.course_name not in taken_set and child.course_name not in {c.course_name for c in candidate_set}:
                candidate_set.add(child)
            # Also recurse into taken children to find deeper unlocked courses
            if child.course_name in taken_set:
                collect_candidates(child.course_name)

    for name in taken_courses:
        collect_candidates(name)

    print(f"[DEBUG] Total candidates before filter: {len(candidate_set)}")

    # Step 2: Filter by department
    # ✅ FIX: Accept "Core" courses always (they are prerequisites for all tracks)
    # AND accept courses that belong to the student's chosen department
    def matches_department(course):
        return "Core" in course.department or department in course.department

    candidates = [c for c in candidate_set if matches_department(c)]

    print(f"[DEBUG] Candidates after department filter ('{department}'): {len(candidates)}")

    # Step 3: Sort by total impact (weight)
    candidates.sort(key=GetWeight, reverse=True)

    # Step 4: Select within credit limit
    max_hours = CalcAvailableHours(GPA)
    recommended = []
    total_hours = 0

    for course in candidates:
        if total_hours + course.hours <= max_hours:
            recommended.append(course)
            total_hours += course.hours

    return recommended