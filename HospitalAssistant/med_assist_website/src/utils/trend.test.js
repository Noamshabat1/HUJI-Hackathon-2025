import {alertText, hourMarks, latestOf, rangeText, scaleOf, seriesOf, WINDOW} from './trend';

const END = new Date('2026-01-02T12:30:00Z').getTime();
const PRESSURE = {low: 101, high: 139, lower_low: 60, lower_high: 89};
const PULSE = {low: 51, high: 100, lower_low: null, lower_high: null};
const at = (name, timestamp, value, diastolic = null) => ({name, timestamp, value, diastolic});

test.each([
    [{value: 128, diastolic: 82}, ''],
    [{value: 150, diastolic: 95}, 'High'],
    [{value: 86, diastolic: 51}, 'Low'],
    [{value: 150, diastolic: 80}, 'High'],
    [{value: 122, diastolic: 95}, 'Lower number high'],
    [{value: 118, diastolic: 52}, 'Lower number low'],
    [{value: 158, diastolic: 55}, 'Upper high, lower low'],
])('blood pressure %o reads as "%s"', (reading, text) => {
    expect(alertText(reading, PRESSURE, false)).toBe(text);
});

test('a reading that gets worse says which way it goes', () => {
    expect(alertText({value: 116}, PULSE, true)).toBe('High, rising');
    expect(alertText({value: 44}, PULSE, true)).toBe('Low, falling');
    expect(alertText({value: 80}, PULSE, false)).toBe('');
    expect(alertText(undefined, PULSE, false)).toBe('');
});

test('the normal range is written with its unit', () => {
    expect(rangeText(PULSE, 'bpm')).toBe('Normal 51 to 100 bpm');
    expect(rangeText({low: 94, high: 100}, '%')).toBe('Normal 94% or more');
    expect(rangeText(PRESSURE, 'mmHg')).toBe('Normal 101/60 to 139/89');
});

test('the newest reading counts, in whatever order they were typed', () => {
    const vitals = [at('HR', '2026-01-02T10:00:00Z', 90), at('HR', '2026-01-02T08:00:00+00:00', 70)];
    expect(latestOf(vitals, 'HR').value).toBe(90);
    expect(latestOf(vitals, 'RR')).toBeUndefined();
});

test('a reading taken on the monitor is on the line, and one taken later is a dot', () => {
    const recording = {start: '2026-01-02T10:00:00Z', HR: [80, null, 82], RR: [], SpO2: [], BP: []};
    const vitals = [at('HR', '2026-01-02T10:02:00Z', 82), at('HR', '2026-01-02T12:30:00Z', 95)];
    const {line, dots} = seriesOf('HR', vitals, recording, END);
    expect(line.map(p => p.value)).toEqual([80, null, 82]);
    expect(dots).toEqual([{minute: WINDOW, value: 95, diastolic: null}]);
});

test('anything older than 24 hours is left out', () => {
    const {dots} = seriesOf('HR', [at('HR', '2026-01-01T12:00:00Z', 70), at('HR', '2026-01-01T13:00:00Z', 71)], null, END);
    expect(dots.map(p => p.value)).toEqual([71]);
});

test('the scale stays the same until a reading doesn\'t fit', () => {
    const heart = {min: 40, max: 140, step: 20};
    expect(scaleOf(heart, [{value: 55}, {value: 130}])).toEqual({low: 40, high: 140, ticks: [40, 60, 80, 100, 120, 140]});
    expect(scaleOf(heart, [{value: 163}])).toMatchObject({low: 40, high: 180});
    expect(scaleOf(heart, [{value: null}])).toMatchObject({low: 40, high: 140});
    expect(scaleOf({min: 5, max: 35, step: 10}, [{value: 7}]).ticks).toEqual([10, 20, 30]);
});

test('hour marks are round hours inside the window', () => {
    const marks = hourMarks(END, 6);
    expect(marks).toHaveLength(4);
    marks.forEach(({minute}) => expect(minute).toBeGreaterThanOrEqual(0));
    expect(marks[1].minute - marks[0].minute).toBe(360);
});
