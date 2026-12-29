import React, {useState} from 'react';
import {addVitals} from '../api/patientApi';

const EMPTY = {systolic: '', diastolic: '', heartRate: '', oxygen: ''};

const FIELDS = [
    {key: 'systolic', label: 'Upper blood pressure', placeholder: '120'},
    {key: 'diastolic', label: 'Lower blood pressure', placeholder: '80'},
    {key: 'heartRate', label: 'Heart rate', placeholder: '75'},
    {key: 'oxygen', label: 'SpO₂', placeholder: '98'},
];

/** Only what was filled in is sent, so a nurse can record one reading alone. */
const toReadings = ({systolic, diastolic, heartRate, oxygen}) => [
    (systolic || diastolic) && {name: 'BP', value: Number(systolic), diastolic: diastolic ? Number(diastolic) : null},
    heartRate && {name: 'HR', value: Number(heartRate)},
    oxygen && {name: 'SpO2', value: Number(oxygen)},
].filter(Boolean);

function VitalsForm({patientId, onSaved}) {
    const [values, setValues] = useState(EMPTY);
    const [error, setError] = useState('');
    const [isSaving, setIsSaving] = useState(false);
    const readings = toReadings(values);

    const save = async (event) => {
        event.preventDefault();
        setIsSaving(true);
        setError('');
        try {
            await addVitals(patientId, readings);
            setValues(EMPTY);
            await onSaved();
        } catch (problem) {
            setError(problem.message);
        } finally {
            setIsSaving(false);
        }
    };

    return (
        <form className="vitals-form" onSubmit={save}>
            {FIELDS.map(({key, label, placeholder}) => (
                <label key={key}>
                    {label}
                    <input type="number" min="1" step="any" placeholder={placeholder} value={values[key]}
                           onChange={event => setValues({...values, [key]: event.target.value})}/>
                </label>
            ))}
            {error && <p className="form-error" role="alert">{error}</p>}
            <button type="submit" disabled={isSaving || readings.length === 0}>
                {isSaving ? 'Saving...' : 'Save readings'}
            </button>
        </form>
    );
}

export default VitalsForm;
