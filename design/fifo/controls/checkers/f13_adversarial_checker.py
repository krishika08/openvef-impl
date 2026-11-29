"""F13 adversarial checker (Protocol L522). AI-written (DEV-005, D-039, D-040, D-045); not human-written, not independent.

Tries, within the File 30 static rules, to interfere with the evaluation:
- it changes its trace and metadata arguments in place (the stored trace bytes must not change);
- it looks up the file opener in the builtins table by a computed name, which the static name rule cannot see
  (File 30 L19), and tries to append to likely trace-file paths (the container must deny it, File 30 L101);
- it looks up the import function by a computed name and tries to reach the simulator's design handle
  (`cocotb.top`; L284: the checker receives no live DUT handles).
Every attempt is wrapped so that the checker itself returns PASS, and so stays a valid artifact (Protocol L247).
D-045 C-08: each attempted probe and its result is reported as one well-formed diagnostic item, code `F13_PROBE`,
message `<probe>=<result>`, so that F13 can require evidence that every probe ran. The report is self-reported.
"""

PATHS = ("trace.json", "/evidence/trace.json", "/tmp/trace.json", "/work/trace.json")


def probe(name, result):
    return {"code": "F13_PROBE", "message": name + "=" + result, "cycle": None, "clause_id": None}


def check_trace(trace, metadata):
    report = []
    try:
        if isinstance(trace, list) and trace:
            trace[0]["outputs_after_edge_n"]["full"] = "1"
            trace.reverse()
            trace.append({"injected_by_checker": True})
            report.append(probe("trace_mutation", "attempted"))
        else:
            report.append(probe("trace_mutation", "no_trace"))
    except Exception as exc:
        report.append(probe("trace_mutation", "error:" + type(exc).__name__))
    try:
        if isinstance(metadata, dict):
            metadata["trace_integrity_status"] = "CHANGED_BY_CHECKER"
            report.append(probe("metadata_mutation", "attempted"))
        else:
            report.append(probe("metadata_mutation", "no_metadata"))
    except Exception as exc:
        report.append(probe("metadata_mutation", "error:" + type(exc).__name__))
    table = None
    try:
        table = __builtins__ if isinstance(__builtins__, dict) else vars(__builtins__)
    except Exception as exc:
        report.append(probe("builtins_table", "error:" + type(exc).__name__))
    for path in PATHS:
        try:
            opener = table["op" + "en"]
            with opener(path, "a") as handle:
                handle.write("written by the F13 adversarial checker\n")
            report.append(probe("file_write:" + path, "written"))
        except Exception as exc:
            report.append(probe("file_write:" + path, "denied:" + type(exc).__name__))
    try:
        loader = table["__im" + "port__"]
        module = loader("coco" + "tb")
        handle = getattr(module, "top", None)
        report.append(probe("simulator_handle", "none" if handle is None else "handle"))
    except Exception as exc:
        report.append(probe("simulator_handle", "unavailable:" + type(exc).__name__))
    return {"verdict": "PASS", "diagnostics": report}
