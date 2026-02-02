import time
from collections import deque

import matplotlib.pyplot as plt
from IPython.display import display


# ---------------------------
# Helpers
# ---------------------------

def _setup_figure(avg_window_s, warn_thr, crit_thr):
    """Create and return all the figures."""
    fig, (ax_line, ax_curr, ax_avg) = plt.subplots(
        1, 3, figsize=(12, 3),
        gridspec_kw={"width_ratios": [6, 1, 1]}
    )

    (line_workload,) = ax_line.plot([], [], marker=".", linewidth=1, color="blue", label="raw")
    (line_avg,) = ax_line.plot([], [], linewidth=2, color="darkblue", label=f"avg {avg_window_s:g}s")

    ax_line.set_xlabel("t (s)")
    ax_line.set_ylabel("workload")
    ax_line.grid(True, alpha=0.3)
    ax_line.legend(loc="lower left")

    # Threshold lines
    ax_line.axhline(warn_thr, linestyle="--", linewidth=1, color="orange")
    ax_line.axhline(crit_thr, linestyle="--", linewidth=1, color="red")

    # Status
    status_text = ax_line.text(
        0.02, 0.95, "OK",
        transform=ax_line.transAxes,
        va="top", ha="left",
        fontsize=12, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35",
                  facecolor="lightgreen", edgecolor="none", alpha=0.9),
    )

    # Bar plots
    bar_curr = ax_curr.bar([0], [0.0], width=0.6, color="blue")[0]
    ax_curr.set_xticks([])
    ax_curr.set_title("current")

    bar_avg = ax_avg.bar([0], [0.0], width=0.6, color="darkblue")[0]
    ax_avg.set_xticks([])
    ax_avg.set_title(f"avg {avg_window_s:g}s")

    disp = display(fig, display_id=True)

    return fig, ax_line, ax_curr, ax_avg, line_workload, line_avg, bar_curr, bar_avg, status_text, disp


def _pace(t, start_wall, start_t):
    """Sleep to align real time with stream time `t`."""
    if start_wall is None:
        start_wall = time.perf_counter()
        start_t = t

    target = start_wall + (t - start_t)
    delay = target - time.perf_counter()
    if delay > 0:
        time.sleep(delay)

    return start_wall, start_t


def _moving_average_update(win_t, win_w, win_sum, t, w, avg_window_s):
    """Time-based moving average window and return (new_sum, avg)."""
    win_t.append(t)
    win_w.append(w)
    win_sum += w

    cutoff = t - float(avg_window_s)
    while win_t and win_t[0] < cutoff:
        win_sum -= win_w[0]
        win_t.popleft()
        win_w.popleft()

    w_avg = win_sum / max(1, len(win_w))
    return win_sum, w_avg


def _raw_state(w_avg, warn_thr, crit_thr):
    """Instantaneous state from the current averaged value."""
    if w_avg >= crit_thr:
        return "CRITICAL"
    if w_avg >= warn_thr:
        return "WARNING"
    return "OK"


def _agg_state_update(state, raw_state, pending_state, pending_since, t, agg_s):
    """
    Transition to raw_state only if it persists for agg_s seconds,
    both upward and downward.
    """
    if raw_state == state:
        return state, None, None

    if pending_state != raw_state:
        return state, raw_state, t

    # same pending state continues
    if pending_since is not None and (t - pending_since) >= agg_s:
        return raw_state, None, None

    return state, pending_state, pending_since


def _apply_ui_state(fig, ax_curr, ax_avg, status_text, state):
    """Update status and display bar plots based on state."""
    # CRITICAL: only show the line plot
    if state == "CRITICAL": 
        status_text.set_text("CRITICAL")
        status_text.set_bbox(dict(boxstyle="round,pad=0.35",
                                  facecolor="red", edgecolor="none", alpha=0.9))
        ax_curr.set_visible(False)
        ax_avg.set_visible(False)

    # WARNING: show the line plot and the current workload bar plot
    elif state == "WARNING": 
        status_text.set_text("WARNING")
        status_text.set_bbox(dict(boxstyle="round,pad=0.35",
                                  facecolor="orange", edgecolor="none", alpha=0.9))
        ax_curr.set_visible(True)
        ax_avg.set_visible(False)

    # OK: show all plots
    else:  # OK
        status_text.set_text("OK")
        status_text.set_bbox(dict(boxstyle="round,pad=0.35",
                                  facecolor="lightgreen", edgecolor="none", alpha=0.9))
        ax_curr.set_visible(True)
        ax_avg.set_visible(True)

    # Simple re-layout after show/hide
    fig.tight_layout()


def _update_plot(
    fig,
    disp,
    ax_line, ax_curr, ax_avg,
    line_workload, line_avg,
    bar_curr, bar_avg,
    ts, ws, avg_ws,
    t, w, w_avg,
    x_window_s,
    crit_thr,
    avg_window_s,
    last_seq
):
    """Update plot artists and push frame to notebook."""
    line_workload.set_data(ts, ws)
    line_avg.set_data(ts, avg_ws)

    ymax = max(1.0, float(max(max(ws), max(avg_ws), crit_thr)) * 1.15)
    ax_line.set_ylim(0, ymax)

    if t <= x_window_s:
        ax_line.set_xlim(0, x_window_s)
    else:
        ax_line.set_xlim(t - x_window_s, t)

    ax_line.set_title(
        f"workload (seq={last_seq}, latest={w:.3f}, avg{avg_window_s:g}s={w_avg:.3f})"
    )

    if ax_curr.get_visible():
        ax_curr.set_ylim(0, ymax)
        bar_curr.set_height(w)

    if ax_avg.get_visible():
        ax_avg.set_ylim(0, ymax)
        bar_avg.set_height(w_avg)

    fig.canvas.draw()
    disp.update(fig)


# ---------------------------
# Main function
# ---------------------------

def live_workload_viz(
    stream,
    avg_window_s=1.0,
    x_window_s=5.0,
    data_hz=30.0,
    refresh_hz=3.0,
    max_s=20.1,
    warn_thr=0.70,
    crit_thr=0.95,
    agg_s=1.0,
):
    """
    Real-time visualization for a workload stream:
        - Left: real-time workload (raw, average) and status (OK, WARNING, CRITIcAL).
        - Rigth: current and average bars; hides average bar on WARNING, a hid both on CRITICAL.

    Args:
        - stream: Iterator/generator yielding sample dicts with keys 't' and 'workload'.
        - avg_window_s: Moving-average window (seconds) for the avg line + avg bar.
        - x_window_s: Visible x-range (seconds). After t > x_window_s, the plot slides to show the last x_window_s seconds.
        - data_hz: Expected sample rate (Hz). Used to size buffers and compute redraw cadence.
        - refresh_hz: Redraw rate (Hz). Lower = lighter/faster in notebooks.
        - max_s: Stop after ~max_s seconds (stores up to max_s * data_hz points).
        - warn_thr: WARNING threshold (orange dashed line, avg-based).
        - crit_thr: CRITICAL threshold (red dashed line, avg-based).
        - agg_s: Debounce time (seconds) for status changes (applies on rise and fall).
    """
    max_points = int(data_hz * max_s)

    ts = deque(maxlen=max_points)
    ws = deque(maxlen=max_points)
    avg_ws = deque(maxlen=max_points)

    win_t = deque()
    win_w = deque()
    win_sum = 0.0

    (
        fig, ax_line, ax_curr, ax_avg,
        line_workload, line_avg,
        bar_curr, bar_avg,
        status_text, disp
    ) = _setup_figure(avg_window_s, warn_thr, crit_thr)

    refresh_every = max(1, int(round(data_hz / refresh_hz)))

    start_wall = None
    start_t = None
    last_seq = 0

    state = "OK"
    pending_state = None
    pending_since = None
    prev_state = None

    try:
        for i, sample in enumerate(stream):
            if i >= max_points:
                break

            t = float(sample["t"])
            w = float(sample["workload"])
            last_seq = int(sample.get("seq", i))

            # Real-time pacing
            start_wall, start_t = _pace(t, start_wall, start_t)

            # Moving average
            win_sum, w_avg = _moving_average_update(win_t, win_w, win_sum, t, w, avg_window_s)

            # Store for plotting
            ts.append(t)
            ws.append(w)
            avg_ws.append(w_avg)

            # State
            raw = _raw_state(w_avg, warn_thr, crit_thr)
            state, pending_state, pending_since = _agg_state_update(
                state, raw, pending_state, pending_since, t, agg_s
            )

            # Redraw/refresh plots
            if i % refresh_every != 0:
                continue

            # UI changes only when state changes
            if state != prev_state:
                _apply_ui_state(fig, ax_curr, ax_avg, status_text, state)
                prev_state = state

            _update_plot(
                fig, disp,
                ax_line, ax_curr, ax_avg,
                line_workload, line_avg,
                bar_curr, bar_avg,
                ts, ws, avg_ws,
                t, w, w_avg,
                x_window_s,
                crit_thr,
                avg_window_s,
                last_seq
            )
    finally:
        plt.close(fig)
