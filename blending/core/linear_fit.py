from blending.core.helpers import datetime_to_excel

def line_from_two_points(t0, y0, t1, y1):
    # Convert times to Excel serial numbers
    t0_num = datetime_to_excel(t0)
    t1_num = datetime_to_excel(t1)

    if t1_num == t0_num:
        raise ValueError("t0 and t1 must be different to define a unique line.")

    slope = (y1 - y0) / (t1_num - t0_num)
    intercept = y0 - slope * t0_num
    return slope, intercept

def predict_line_from_times(times, slope, intercept):

    t_num = datetime_to_excel(times)  # vectorized
    return slope * t_num + intercept

def line_from_two_points_and_predict(t0, y0, t1, y1, times):
    slope, intercept = line_from_two_points(t0, y0, t1, y1)
    y_pred = predict_line_from_times(times, slope, intercept)
    return slope, intercept, y_pred