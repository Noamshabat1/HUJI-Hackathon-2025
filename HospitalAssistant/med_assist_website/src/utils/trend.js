/** The numbers behind the vitals monitor: which time and scale it shows, and what is out of range. */
export const MINUTE = 60000;
export const WINDOW = 24 * 60; // minutes

const byTime = (a, b) => new Date(a.timestamp) - new Date(b.timestamp);

/** The newest reading of one type, or undefined. */
export const latestOf = (vitals, type) => vitals.filter(v => v.name === type).sort(byTime).at(-1);

/**
 * One vital sign over the 24 hours that end at `end`, as {minute, value, diastolic}.
 *   line: what the monitor stored each minute, null where the sensor gave nothing
 *   dots: readings staff took when the patient wasn't on the monitor
 */
export const seriesOf = (type, vitals, recording, end) => {
    const start = end - WINDOW * MINUTE;
    const minuteOf = time => (new Date(time).getTime() - start) / MINUTE;
    const isInside = ({minute}) => minute >= 0 && minute <= WINDOW;

    const offset = recording ? minuteOf(recording.start) : 0;
    const line = !recording ? [] : type === 'BP'
        ? recording.BP.map(cuff => ({...cuff, minute: offset + cuff.minute}))
        : recording[type].map((value, index) => ({minute: offset + index, value}));
    const recordedUntil = recording ? offset + recording.HR.length - 1 : -Infinity;

    const dots = vitals
        .filter(v => v.name === type)
        .map(v => ({minute: minuteOf(v.timestamp), value: v.value, diastolic: v.diastolic}))
        .filter(({minute}) => minute < offset || minute > recordedUntil);
    return {line: line.filter(isInside), dots: dots.filter(isInside)};
};

/** Every patient gets the same scale. It grows by whole steps when a reading doesn't fit. */
export const scaleOf = ({min, max, step}, points) => {
    const values = points.flatMap(p => [p.value, p.diastolic]).filter(v => v != null);
    const lowest = Math.min(min, ...values);
    const highest = Math.max(max, ...values);
    const low = lowest < min ? Math.floor(lowest / step) * step : min;
    const high = highest > max ? Math.ceil(highest / step) * step : max;
    const ticks = [];
    for (let tick = Math.ceil(low / step) * step; tick <= high; tick += step) ticks.push(tick);
    return {low, high, ticks};
};

/** '18:00', or '6 PM' where people use a 12-hour clock. */
const hourLabel = (time) => {
    const isTwelveHour = new Intl.DateTimeFormat([], {hour: 'numeric'}).resolvedOptions().hour12;
    return time.toLocaleTimeString([], isTwelveHour ? {hour: 'numeric'} : {hour: '2-digit', minute: '2-digit'});
};

/** The round hours inside the window, on the reader's own clock. */
export const hourMarks = (end, every) => {
    const start = end - WINDOW * MINUTE;
    const mark = new Date(start);
    mark.setMinutes(0, 0, 0);
    const marks = [];
    for (; mark.getTime() <= end; mark.setHours(mark.getHours() + 1)) {
        if (mark.getTime() >= start && mark.getHours() % every === 0) {
            marks.push({minute: (mark.getTime() - start) / MINUTE, label: hourLabel(mark)});
        }
    }
    return marks;
};

const side = (value, low, high) => value < low ? 'low' : value > high ? 'high' : '';

/**
 * What to say next to a reading that is out of range: 'High', or 'High, rising' when it is getting
 * worse. '' for a normal one. Blood pressure says so when only one of its numbers is out.
 */
export const alertText = (reading, range, isWorse) => {
    const text = outOfRange(reading, range);
    if (!text || !isWorse) return text;
    return `${text}, ${reading.value < range.low ? 'falling' : 'rising'}`;
};

const outOfRange = (reading, range) => {
    if (!reading || !range) return '';
    const upper = side(reading.value, range.low, range.high);
    const lower = reading.diastolic == null ? '' : side(reading.diastolic, range.lower_low, range.lower_high);
    if (upper && lower && upper !== lower) return `Upper ${upper}, lower ${lower}`;
    if (upper) return upper === 'high' ? 'High' : 'Low';
    return lower && `Lower number ${lower}`;
};

/** 'Normal 51 to 100 bpm', short enough for one line. */
export const rangeText = ({low, high, lower_low: lowerLow, lower_high: lowerHigh}, unit) => {
    if (lowerLow != null) return `Normal ${low}/${lowerLow} to ${high}/${lowerHigh}`;
    return unit === '%' ? `Normal ${low}% or more` : `Normal ${low} to ${high} ${unit}`;
};
