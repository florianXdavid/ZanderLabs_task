# Workload Visualization Prototype (real-time + adaptive UI)


## Files

- **`workload_visualization.py`**: Implements a real-time visualization function for a workload stream.
- **`workload_task.ipynb`**: Notebook to run the prototype.
- **`demo.mp4`**: Screen recording showing the prototype running.


## Scope and purpose
- **Visualization of workload in real time**
- **Automatic adaptation of the UI** to simplify information when workload is too high


## Choices
- **Simple threshold-based status definition** (`OK` / `WARNING` / `CRITICAL`) from the moving-average workload. 
- **Moving average** to reduce noise and prevent rapid oscillations in status.
- **Latency / debounce** (`agg_s`) so transitions only happen if a new state persists long enough (prevents flickering transitions that are more distracting than helpful). 
- **Redraw cadence** (`refresh_hz`) to keep rendering lightweight and real-time in the notebook.


## Not implemented
- No standalone UI/app outside the notebook.
- The current adaptation is **hard show/hide**: in `CRITICAL` the bar plots disappear entirely, but it’s not the most efficient for the end-user. Fading could be smoother than removing layout elements. 

## Time spent
- ~**2h30** total (understanding provided data/code/task, defining an objective, implementing, documenting)

## Note
- Please note that chatGPT was used to implement some helper/visualization functions (in particular the _setup_figure function). It was **not** used to define the prototype or the design choices.
