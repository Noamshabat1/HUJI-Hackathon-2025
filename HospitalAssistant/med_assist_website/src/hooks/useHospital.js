import {useCallback, useEffect, useRef, useState} from 'react';
import {fetchHospital} from '../api/patientApi';

const REFRESH_MS = 15000;

/**
 * The hospital as the server has it now, refreshed quietly in the background.
 * After a change, call reload() to see it at once.
 */
export default function useHospital() {
    const [hospital, setHospital] = useState(null);
    const [error, setError] = useState(null);
    const latest = useRef(0);

    const reload = useCallback(async () => {
        const turn = ++latest.current;
        try {
            const data = await fetchHospital();
            if (turn !== latest.current) return; // a newer answer is on its way
            setHospital(data);
            setError(null);
        } catch (problem) {
            if (turn === latest.current) setError(problem.message);
        }
    }, []);

    useEffect(() => {
        reload();
        const timer = setInterval(reload, REFRESH_MS);
        return () => {
            clearInterval(timer);
            latest.current += 1; // ignore answers that arrive after leaving
        };
    }, [reload]);

    return {
        hospital,
        patients: hospital ? hospital.wards.flatMap(ward => ward.patients) : [],
        error,
        reload,
    };
}
