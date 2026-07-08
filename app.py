from datetime import date

import streamlit as st

from pawpal_system import (
    Category,
    Owner,
    OwnerPreferences,
    Pet,
    Priority,
    Scheduler,
    Species,
    Task,
)

st.set_page_config(page_title="PawPal+", page_icon="🐾", layout="centered")

st.title("🐾 PawPal+")
st.caption("Plan your pet's care day around the time and priorities you set.")

# --- Owner + pet info ----------------------------------------------------------

st.subheader("Owner & Pet")
col_o, col_p, col_s = st.columns(3)
with col_o:
    owner_name = st.text_input("Owner name", value="Jordan")
with col_p:
    pet_name = st.text_input("Pet name", value="Mochi")
with col_s:
    species = st.selectbox("Species", [s.value for s in Species])

# --- Constraints / preferences -------------------------------------------------

st.subheader("Constraints")
col_t, col_start, col_group = st.columns(3)
with col_t:
    available_minutes = st.number_input(
        "Time available (min)", min_value=5, max_value=720, value=120, step=5
    )
with col_start:
    preferred_start = st.text_input("Preferred start (HH:MM)", value="08:00")
with col_group:
    group_by_category = st.checkbox("Group by category", value=False)

blackout_raw = st.text_input(
    "Blackout windows (comma-separated HH:MM-HH:MM)",
    value="",
    help="Times no task may run, e.g. '12:00-13:00, 17:00-17:30'.",
)

# --- Tasks ---------------------------------------------------------------------

st.subheader("Tasks")
st.caption("Add the care tasks you want PawPal+ to fit into the day.")

if "tasks" not in st.session_state:
    st.session_state.tasks = []

col1, col2, col3, col4 = st.columns(4)
with col1:
    task_title = st.text_input("Task title", value="Morning walk")
with col2:
    duration = st.number_input("Duration (min)", min_value=1, max_value=240, value=20)
with col3:
    priority = st.selectbox("Priority", [p.value for p in Priority], index=2)
with col4:
    category = st.selectbox("Category", [c.value for c in Category])

if st.button("Add task"):
    st.session_state.tasks.append(
        {
            "title": task_title,
            "duration_minutes": int(duration),
            "priority": priority,
            "category": category,
        }
    )

if st.session_state.tasks:
    st.write("Current tasks:")
    st.table(st.session_state.tasks)
    if st.button("Clear tasks"):
        st.session_state.tasks = []
else:
    st.info("No tasks yet. Add one above.")

st.divider()

# --- Build schedule ------------------------------------------------------------

st.subheader("Build Schedule")

if st.button("Generate schedule", type="primary"):
    if not st.session_state.tasks:
        st.warning("Add at least one task first.")
    else:
        blackout_times = [w.strip() for w in blackout_raw.split(",") if w.strip()]
        prefs = OwnerPreferences(
            available_minutes=int(available_minutes),
            preferred_start_time=preferred_start.strip() or "08:00",
            blackout_times=blackout_times,
            group_by_category=group_by_category,
        )

        owner = Owner(owner_name, prefs)
        owner.add_pet(Pet(pet_name, Species(species)))

        tasks = [
            Task(
                title=t["title"],
                duration_minutes=t["duration_minutes"],
                priority=Priority(t["priority"]),
                category=Category(t["category"]),
            )
            for t in st.session_state.tasks
        ]

        try:
            plan = Scheduler(prefs).build_plan(tasks, date.today())
        except ValueError:
            st.error("Check your time formats — start and blackout windows must be HH:MM.")
        else:
            st.success(
                f"Plan for {pet_name}: {len(plan.scheduled)} task(s) scheduled, "
                f"{plan.total_minutes} min total."
            )
            if plan.scheduled:
                st.table(plan.to_table())
            if plan.skipped:
                st.warning(
                    "Skipped (no time left): "
                    + ", ".join(t.title for t in plan.skipped)
                )

            with st.expander("Why this plan?", expanded=True):
                st.text(plan.explain())
