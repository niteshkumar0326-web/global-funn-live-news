"""One JSON-answer helper for the engine's writing jobs (newsdesk, FunnCut, topic refill) that never depends on one
free quota: Groq (llama), then OpenRouter (free models), then Gemini (flash-lite first: the most free requests),
whichever keys are saved in CreatorPulse Settings. Returns parsed JSON."""
import json, re, time
import pulse

DEAD = set()  # models that answered 404 (retired) — skipped for the rest of the run


def _parse(t):
    t = re.sub(r"```(json)?", "", t)
    a = min([x for x in (t.find("{"), t.find("[")) if x >= 0] or [0]); b = max(t.rfind("}"), t.rfind("]"))
    body = re.sub(r",\s*([}\]])", r"\1", t[a:b + 1])
    try: return json.loads(body)
    except Exception:
        import json_repair
        return json_repair.loads(body)


def _openai(url, key, model, sys_msg, user, max_new):
    r = pulse.req(url, "POST", {"model": model, "messages": [{"role": "system", "content": sys_msg}, {"role": "user", "content": user}],
                                "temperature": 0.6, "max_tokens": max_new, "response_format": {"type": "json_object"}},
                  headers={"Authorization": "Bearer " + key}, timeout=180)
    return r["choices"][0]["message"]["content"]


def ask_json(sys_msg, user, max_new=6000, prefer=None):
    s = pulse.settings(); errs = []
    order = prefer or ["groq", "openrouter", "gemini"]
    for p in order:
        try:
            if p == "groq" and s.get("groq_key"):
                for m in ("openai/gpt-oss-120b", "qwen/qwen3.6-27b"):  # llama-3.3-70b-versatile was retired by Groq on 16 Aug 2026
                    if m in DEAD: continue
                    try: return _parse(_openai("https://api.groq.com/openai/v1/chat/completions", s["groq_key"], m, sys_msg, user, min(max_new, 8000)))
                    except Exception as e:
                        if "404" in str(e) or "decommissioned" in str(e): DEAD.add(m)
                        errs.append(f"groq {m}: {str(e)[:80]}")
            if p == "openrouter" and s.get("openrouter_key"):
                for m in ("meta-llama/llama-3.3-70b-instruct:free", "deepseek/deepseek-chat-v3-0324:free"):
                    if m in DEAD: continue
                    try: return _parse(_openai("https://openrouter.ai/api/v1/chat/completions", s["openrouter_key"], m, sys_msg, user, min(max_new, 8000)))
                    except Exception as e:
                        if "404" in str(e): DEAD.add(m)
                        errs.append(f"openrouter {m}: {str(e)[:80]}")
            if p == "gemini" and s.get("gemini_key"):
                import movie
                g = movie.GeminiLLM(s["gemini_key"])
                lite = [m for m in g.models if "lite" in m]; fl = [m for m in g.models if "flash" in m and m not in lite]
                g.models = [m for m in lite + fl + [m for m in g.models if m not in lite + fl] if m not in DEAD]
                g.model = movie.GOOD_MODEL[0] if movie.GOOD_MODEL and movie.GOOD_MODEL[0] in g.models else g.models[0]
                return g.ask_json(sys_msg, user, max_new)
        except Exception as e:
            errs.append(f"{p}: {str(e)[:120]}")
    raise RuntimeError("koi AI jawab nahi de paya — " + " | ".join(errs)[:400])
