import streamlit as st

from app.streamlit_common import stream_query

st.title("Pipeline")

STAGES = ["planner", "router", "executor", "critic", "verifier", "assembler"]

if "pipeline_last" not in st.session_state:
    st.session_state.pipeline_last = None

prompt = st.text_input("Query")
run = st.button("Run", disabled=not prompt)

if run and prompt:
    cols = st.columns(len(STAGES))
    boxes = {stage: cols[i].empty() for i, stage in enumerate(STAGES)}
    for stage in STAGES:
        boxes[stage].info(f"**{stage}**\n\nWaiting")

    counts: dict[str, int] = {}
    last_data: dict[str, dict] = {}
    final_response = ""
    error = None

    for payload in stream_query(prompt):
        node = payload.get("node", "")
        data = payload.get("data", {})

        if node == "done":
            break
        if node == "error":
            error = data
            break
        if node == "memory_write":
            continue
        if node not in boxes:
            continue

        counts[node] = counts.get(node, 0) + 1
        last_data[node] = data
        retry_str = f" (↻ retried {counts[node] - 1}x)" if counts[node] > 1 else ""

        if node == "critic" and data.get("passed") is False:
            boxes[node].error(f"**{node}**\n\nFailed{retry_str}")
        else:
            boxes[node].success(f"**{node}**\n\nCompleted{retry_str}")

        if node == "assembler":
            final_response = data.get("final_response", "") or ""

    if error:
        st.error(error)

    st.session_state.pipeline_last = {
        "prompt": prompt,
        "final_response": final_response,
        "stages": last_data,
    }

if st.session_state.pipeline_last:
    last = st.session_state.pipeline_last
    st.subheader("Result")
    st.markdown(last["final_response"] or "(no response)")
    st.subheader("Stage details")
    for node, data in last["stages"].items():
        with st.expander(node):
            st.json(data)
