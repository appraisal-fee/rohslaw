"""여러 CPU 코어로 나눠 처리한다.

- 찾기: PDF는 쪽 묶음, 그림은 장 묶음, 문서는 파일 단위로 나눠 동시에 처리
- 만들기: 파일마다 동시에, 큰 PDF는 쪽 묶음으로 나눠 동시에 처리한 뒤 합침
- 한글·구형 오피스 변환(hwp·doc·xls·ppt)은 프로그램끼리 부딪히지 않게 차례로 처리
"""
from __future__ import annotations

import math
import multiprocessing as mp
import os
from concurrent.futures import ProcessPoolExecutor, as_completed

from . import handlers as H

_pool: ProcessPoolExecutor | None = None


def workers() -> int:
    n = os.cpu_count() or 2
    return max(1, min(8, n if n <= 4 else n - 1))


def get_pool() -> ProcessPoolExecutor | None:
    global _pool
    if workers() < 2:
        return None
    if _pool is None:
        _pool = ProcessPoolExecutor(max_workers=workers(), mp_context=mp.get_context("spawn"))
    return _pool


def warm_up():
    """프로그램을 켤 때 미리 일꾼을 띄워 둔다(첫 작업이 빨라짐)."""
    p = get_pool()
    if p:
        for _ in range(workers()):
            p.submit(_noop)


def _noop():
    return 0


def shutdown():
    global _pool
    if _pool is not None:
        _pool.shutdown(wait=False, cancel_futures=True)
        _pool = None


def _chunks(n, parts, minimum=2):
    size = max(minimum, math.ceil(n / max(parts, 1)))
    return [range(i, min(i + size, n)) for i in range(0, n, size)]


# ── 찾기 ─────────────────────────────────────────────
def analyze(paths, opts, progress, pages=None):
    """→ (docs, errors). pages: 파일 → 인식할 쪽 번호 목록(0부터). 없으면 모든 쪽."""
    pages = pages or {}
    docs, errors = {}, {}
    plan = []  # (path, kind, n)
    for p in paths:
        try:
            ext = os.path.splitext(p)[1].lower()
            if ext in H.PDF_EXT:
                plan.append((p, "pdf", H.pdf_page_count(p)))
            elif ext in H.IMAGE_EXT:
                plan.append((p, "img", H.image_frame_count(p)))
            elif ext in H.LEGACY or ext in H.TEXT_EXT:
                plan.append((p, "inline", 1))
            else:
                plan.append((p, "whole", 1))
        except Exception as e:  # noqa: BLE001
            errors[p] = str(e)
    sel = {}  # 파일 → 실제 인식할 쪽 목록
    for p, kind, n in plan:
        if kind in ("pdf", "img"):
            want = pages.get(p)
            sel[p] = sorted(i for i in want if 0 <= i < n) if want else list(range(n))
    total_units = sum(len(sel[p]) if p in sel else n for p, k, n in plan if k != "inline")
    pool = get_pool() if total_units >= 3 else None
    W = workers()
    parts: dict = {}
    futs = {}
    done_units = 0
    total = max(sum(len(sel[p]) if p in sel else n for p, _, n in plan), 1)

    def tick(msg):
        progress(msg, done_units, total)

    # 일감 나누기
    for p, kind, n in plan:
        if kind in ("pdf", "img"):
            fn = H.analyze_pdf_pages if kind == "pdf" else H.analyze_image_frames
            parts[p] = []
            todo = sel[p]
            if pool and todo:
                k = len(todo)
                per = max(1, min(W * 2, math.ceil(k / 3)))
                for ch in _chunks(k, per, 2 if k > 6 else 1):
                    idx = [todo[i] for i in ch]
                    futs[pool.submit(fn, p, idx, opts)] = (p, len(idx))
            else:
                futs[("inline", p, kind)] = (p, len(todo))
        elif kind == "whole":
            if pool:
                futs[pool.submit(H.load_whole, p, opts)] = (p, 1)
            else:
                futs[("inline", p, kind)] = (p, 1)

    # 다른 프로세스가 일하는 동안 이쪽은 변환·글 파일을 처리
    for p, kind, n in plan:
        if kind != "inline":
            continue
        try:
            tick(f"{os.path.basename(p)} 읽는 중")
            d = H.open_document(p)
            d.load(opts, lambda m: tick(m))
            docs[p] = d
        except Exception as e:  # noqa: BLE001
            errors[p] = str(e)
        done_units += 1

    pending = [f for f in futs if not isinstance(f, tuple)]
    for key, (p, n) in list(futs.items()):
        if isinstance(key, tuple):  # 한 프로세스로 처리
            _, p, kind = key
            try:
                tick(f"{os.path.basename(p)} 읽는 중")
                if kind == "whole":
                    d = H.open_document(p)
                    d.load(opts, lambda m: tick(m))
                    docs[p] = d
                else:
                    fn = H.analyze_pdf_pages if kind == "pdf" else H.analyze_image_frames
                    parts[p].extend(fn(p, sel[p], opts) if sel[p] else [])
            except Exception as e:  # noqa: BLE001
                errors[p] = str(e)
            done_units += n
    for f in as_completed(pending):
        p, n = futs[f]
        done_units += n
        try:
            r = f.result()
            if isinstance(r, H.Document):
                r.adopt()
                docs[p] = r
            else:
                parts[p].extend(r)
        except Exception as e:  # noqa: BLE001
            errors[p] = str(e)
        tick(f"찾는 중 · {done_units}/{total}쪽")
    for p, res in parts.items():
        if p in errors or p in docs:
            continue
        d = H.open_document(p)
        n = next(n for q, _, n in plan if q == p)
        d.assemble(res, total=n)
        docs[p] = d
    ro = opts.get("records_only", True)
    for d in docs.values():
        for vp in d.vpages:
            vp.target = (vp.kind != "법원·기관 서류") or not ro
    return docs, errors


# ── 만들기 ───────────────────────────────────────────
def _save_job(doc, mapping, out, opts):
    before = len(doc.notes)
    n = doc.save(mapping, out, opts)
    doc.release()
    return n, getattr(doc, "saved_as", out), doc.notes[before:]


def _check_job(out, findings, mapping, never, opts, keep=""):
    return H.recheck(out, findings, mapping, never, opts, keep)


def make(jobs, mapping, opts, progress, do_check, never, findings_of):
    """jobs: [(doc, out_path)] → [{"changed", "out", "warns", "check", "notes"}] (jobs 순서)"""
    W = workers()
    pdf_pages = sum(len(d.vpages) for d, _ in jobs if isinstance(d, H.PdfDocument))
    pool = get_pool() if (len(jobs) >= 2 or pdf_pages >= 16) else None
    res = [{"changed": 0, "out": out, "warns": [], "check": "-", "notes": []} for _, out in jobs]
    futs = {}
    split = {}  # i → [(range, part_path, future)]
    total = len(jobs) + (len(jobs) if do_check else 0)
    done = 0
    tmp = H.tmp_dir(opts)
    for i, (d, out) in enumerate(jobs):
        if isinstance(d, H.LegacyDocument) or isinstance(d, H.TextDocument) or not pool:
            continue
        if isinstance(d, H.PdfDocument) and len(d.vpages) >= 16:
            per = max(2, min(W * 2, len(d.vpages) // 8))
            split[i] = []
            for k, ch in enumerate(_chunks(len(d.vpages), per, 8)):
                idx = [x for x in ch if not (getattr(d, "only_selected", False) and d.vpages[x].skipped)]
                if not idx:
                    continue
                part = os.path.join(tmp, f"part_{i}_{k}.pdf")
                split[i].append(pool.submit(H.save_pdf_part, d, mapping, idx, part, opts))
                split[i][-1].part = part
        else:
            futs[pool.submit(_save_job, d, mapping, out, opts)] = i

    # 이쪽에서 처리할 것
    for i, (d, out) in enumerate(jobs):
        if i in split or i in futs.values():
            continue
        progress(f"{d.name} 만드는 중", done, total)
        try:
            before = len(d.notes)
            n = d.save(mapping, out, opts)
            res[i].update(changed=n, out=getattr(d, "saved_as", out), notes=d.notes[before:])
        except Exception as e:  # noqa: BLE001
            res[i].update(check="실패", warns=[f"만들기 실패: {e}"])
        done += 1
        progress(f"만드는 중 · {done}/{len(jobs)}", done, total)

    for f in as_completed(list(futs)):
        i = futs[f]
        try:
            n, real, notes = f.result()
            res[i].update(changed=n, out=real, notes=notes)
        except Exception as e:  # noqa: BLE001
            res[i].update(check="실패", warns=[f"만들기 실패: {e}"])
        done += 1
        progress(f"만드는 중 · {done}/{len(jobs)}", done, total)

    for i, fl in split.items():
        d, out = jobs[i]
        try:
            n = sum(f.result() for f in fl)
            d.save(mapping, out, opts, parts=[f.part for f in fl])
            res[i].update(changed=n, out=out)
        except Exception as e:  # noqa: BLE001
            res[i].update(check="실패", warns=[f"만들기 실패: {e}"])
        finally:
            for f in fl:
                try:
                    os.remove(f.part)
                except OSError:
                    pass
        done += 1
        progress(f"만드는 중 · {done}/{len(jobs)}", done, total)

    if do_check:
        cf = {}
        for i, (d, _) in enumerate(jobs):
            if res[i]["check"] == "실패":
                continue
            keep = "\n".join(vp.page_text for vp in d.vpages if not vp.target or vp.skipped)
            args = (res[i]["out"], findings_of(d), mapping, never, opts, keep)
            if pool:
                cf[pool.submit(_check_job, *args)] = i
            else:
                cf[i] = args
        for i in [k for k in cf if isinstance(k, int)]:
            try:
                w = _check_job(*cf[i])
                res[i].update(warns=w, check="이상 없음" if not w else f"확인 필요 {len(w)}건")
            except Exception as e:  # noqa: BLE001
                res[i].update(check="검사 못 함", warns=[f"재검사 실패: {e}"])
            done += 1
            progress(f"다시 검사 · {done - len(jobs)}/{len(jobs)}", done, total)
        for f in as_completed([k for k in cf if not isinstance(k, int)]):
            i = cf[f]
            try:
                w = f.result()
                res[i].update(warns=w, check="이상 없음" if not w else f"확인 필요 {len(w)}건")
            except Exception as e:  # noqa: BLE001
                res[i].update(check="검사 못 함", warns=[f"재검사 실패: {e}"])
            done += 1
            progress(f"다시 검사 · {done - len(jobs)}/{len(jobs)}", done, total)
    return res
