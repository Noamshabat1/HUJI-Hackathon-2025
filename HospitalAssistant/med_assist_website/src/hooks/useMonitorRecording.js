import {useEffect, useState} from 'react';
import {fetchMonitor} from '../api/patientApi';

/** What the bedside monitor stored for a patient, or null. It never changes, so it is read once. */
export default function useMonitorRecording(patientId) {
    const [recording, setRecording] = useState(null);

    useEffect(() => {
        let isCurrent = true;
        setRecording(null);
        fetchMonitor(patientId)
            .then(answer => isCurrent && setRecording(answer))
            .catch(() => {}); // the readings in the record still show, and the page says the server is down
        return () => {
            isCurrent = false;
        };
    }, [patientId]);

    return recording;
}
