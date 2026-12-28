import streamlit as st

from app.streamlit_common import render_status_sidebar, stream_query

render_status_sidebar()

st.title("Chat")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "routing_info" not in st.session_state:
    st.session_state.routing_info = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Ask Chiro anything…"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        response_placeholder = st.empty()
        status_placeholder = st.empty()

        full_response = ""
        stages: list[dict] = []
        routing_data: dict = {
            "subtasks": [],
            "chosen_model_ids": {},
            "routing_details": {},
            "meta_model": None,
            "meta_provider": None,
            "results": {},
            "stages": stages,
        }

        for payload in stream_query(prompt):
            node = payload.get("node", "")
            data = payload.get("data", {})

            if node == "done":
                break
            if node == "error":
                full_response = f"Error: {data}"
                break
            if node == "memory_write":
                continue

            stages.append({"node": node, "data": data})

            if node == "planner" and "subtasks" in data:
                routing_data["subtasks"] = data["subtasks"]
                routing_data["meta_model"] = data.get("meta_model")
                routing_data["meta_provider"] = data.get("meta_provider")
                status_placeholder.caption(f"Planning… {len(data['subtasks'])} subtask(s)")

            if node == "router" and "chosen_model_ids" in data:
                routing_data["chosen_model_ids"].update(data["chosen_model_ids"])
                routing_data["routing_details"].update(data.get("routing_details") or {})
                status_placeholder.caption(f"Routing → {data['chosen_model_ids']}")

            if node == "executor" and "results" in data:
                routing_data["results"].update(data["results"])
                status_placeholder.caption("Executing…")

            if node == "critic":
                status_placeholder.caption("Critiquing…")

            if node == "verifier" and "results" in data:
                routing_data["results"].update(data["results"])
                status_placeholder.caption("Verifying…")

            if node == "assembler" and "final_response" in data:
                full_response = data["final_response"] or ""
                response_placeholder.markdown(full_response)

        response_placeholder.markdown(full_response or "(no response)")
        status_placeholder.empty()

        st.session_state.messages.append({"role": "assistant", "content": full_response})
        st.session_state.routing_info.append(routing_data)

if st.session_state.routing_info:
    last = st.session_state.routing_info[-1]
    with st.expander("How this was answered", expanded=False):
        subtasks = last.get("subtasks", [])
        chosen = last.get("chosen_model_ids", {})
        details = last.get("routing_details", {})
        results = last.get("results", {})

        st.subheader("Meta model (planning)")
        meta_model = last.get("meta_model")
        if meta_model:
            st.markdown(f"**{meta_model}** — provider `{last.get('meta_provider') or '?'}`")
        else:
            st.caption("Meta selection not reported.")

        if subtasks:
            st.subheader("Subtask DAG (task models)")
            for s in subtasks:
                sid = s.get("id", "?")
                detail = details.get(sid, {})
                model = detail.get("model") or chosen.get(sid, "?")
                provider = detail.get("provider") or "?"
                score = detail.get("score")
                agent = detail.get("agent") or "?"
                result = results.get(sid, {})
                confidence = result.get("confidence") if result else None
                deps = s.get("depends_on", [])
                dep_str = f" (depends on: {', '.join(deps)})" if deps else ""
                caps = detail.get("capabilities") or s.get("required_capabilities", {})
                top_cap = max(caps, key=caps.get) if caps else "?"
                score_str = f" score={score:.3f}" if isinstance(score, float) else ""
                conf_str = f" confidence={confidence:.2f}" if isinstance(confidence, float) else ""
                st.markdown(
                    f"**{sid}** `{top_cap}` · agent `{agent}` → **{model}** "
                    f"(provider `{provider}`){score_str}{conf_str}{dep_str}"
                )

        st.subheader("Pipeline stages")
        if last.get("stages"):
            for stage in last["stages"]:
                st.markdown(f"**{stage['node']}**")
                st.json(stage["data"], expanded=False)
        else:
            st.caption("No routing data available.")
