/** A time today shows the hour. Any other day shows the date too. */
export const formatTime = (iso) => {
    const time = new Date(iso);
    const clock = {hour: '2-digit', minute: '2-digit'};
    const isToday = time.toDateString() === new Date().toDateString();
    return time.toLocaleString([], isToday ? clock : {day: 'numeric', month: 'short', ...clock});
};

export const formatPercent = (share) => `${Math.round(share * 100)}%`;

export const formatDays = (days) => days < 1 ? 'less than a day' : `${days} ${days === 1 ? 'day' : 'days'}`;

/** A blood pressure has two numbers, everything else has one. */
export const formatReading = ({value, diastolic}) => diastolic == null ? `${value}` : `${value}/${diastolic}`;
