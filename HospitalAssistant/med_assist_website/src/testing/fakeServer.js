/** Two patients who differ in everything, and a server that remembers changes. */
const reading = (name, value, unit, hour, diastolic = null) =>
    ({name, value, unit, diastolic, timestamp: `2026-01-01T0${hour}:00:00+00:00`});

const patient = (details) => ({
    ward_id: 'A1', preferred_language: 'hebrew', risk_score: 0, days_in_hospital: 2, appointments: [],
    allergies: [], medications: [], conditions: [], abnormal_vitals: [], worsening_vitals: [],
    pending_items: [], blockers: [],
    social_profile: {living_situation: 'family', caregiver_available: true, home_address: 'Haifa', support_contacts: []},
    ...details,
});

const normalRanges = {
    BP: {low: 101, high: 139, lower_low: 60, lower_high: 89}, HR: {low: 51, high: 100, lower_low: null, lower_high: null},
    RR: {low: 12, high: 20, lower_low: null, lower_high: null}, SpO2: {low: 94, high: 100, lower_low: null, lower_high: null},
};

const recording = {
    start: '2026-01-01T00:56:00+00:00',
    HR: [112, 115, null, 117, 118], RR: [20, 21, 20, 22, 22], SpO2: [88, 87, null, null, 86],
    BP: [{minute: 0, value: 148, diastolic: 92}, {minute: 4, value: 150, diastolic: 95}],
};

const makePatients = () => [
    patient({
        patient_id: 'P-1', name: 'Dana Levi', age: 40, room: '1A', reason: 'Asthma', status: 'ready_for_discharge',
        assigned_staff: ['Dr. Cohen (Surgeon)', 'Maya Rubin (Nurse)'], allergies: null,
        vitals: [reading('BP', 110, 'mmHg', 1, 70), reading('HR', 71, 'bpm', 1), reading('SpO2', 99, '%', 1)],
    }),
    patient({
        patient_id: 'P-2', name: 'Omer Katz', age: 80, room: '2B', reason: 'Pneumonia', status: 'urgent',
        assigned_staff: ['Maya Rubin (Nurse)'], allergies: ['Penicillin'], risk_score: 0.45,
        vitals: [reading('BP', 150, 'mmHg', 1, 95), reading('HR', 118, 'bpm', 1), reading('SpO2', 86, '%', 1)],
        abnormal_vitals: ['BP', 'HR', 'SpO2'], worsening_vitals: ['SpO2'],
        blockers: [{kind: 'item', what: 'Blood test', role: 'Lab', item_id: 'i-1'}, {kind: 'vital', what: 'Oxygen (SpO2) is 86%', role: 'Doctor'}],
    }),
];

const answer = (status, body) => ({status, ok: status < 400, json: async () => body});

export function startFakeServer() {
    const state = {patients: makePatients(), calls: [], isDown: false, isExpired: false};

    const hospital = () => ({
        hospital_id: 'H', name: 'City General', total_capacity: 10, total_occupied: state.patients.length,
        total_free_beds: 10 - state.patients.length, utilisation: 0.2, average_patient_risk: 0.23,
        average_days_in_hospital: 2, bottlenecks: [], normal_ranges: normalRanges,
        wards: [{
            ward_id: 'A1', name: 'Internal Medicine', capacity: 10, occupancy: state.patients.length, load_factor: 0.2,
            is_overloaded: false, average_risk: 0.23, patients: state.patients,
        }],
    });

    const routes = [
        ['POST', /^\/login$/, (_, body) => body.password === 'right'
            ? answer(200, {token: 't', user: {username: 'doctor1', name: 'Dr. Test', title: 'Doctor', function: 'doctor'}})
            : answer(401, {detail: 'Invalid username or password'})],
        ['POST', /^\/logout$/, () => answer(204, null)],
        ['GET', /^\/hospital$/, () => answer(200, hospital())],
        ['GET', /^\/assistant$/, () => answer(200, {provider: 'record', model: null})],
        ['GET', /^\/notifications$/, () => answer(200, [{
            notification_id: 'n-1', patient_id: 'P-2', patient_name: 'Omer Katz', room: '2B', role: 'Doctor',
            message: 'Needs attention: Oxygen (SpO2) 86%', time: '2026-01-01T01:00:00+00:00', read: !!state.isRead,
        }])],
        ['POST', /^\/notifications\/read$/, () => {
            state.isRead = true;
            return answer(204, null);
        }],
        ['GET', /^\/patients\/([^/]+)\/monitor$/, ([, id]) => state.isMonitorDown
            ? answer(500, null)
            : answer(200, id === 'P-2' ? recording : null)],
        ['POST', /^\/patients\/([^/]+)\/vitals$/, ([, id], body) => {
            const units = {BP: 'mmHg', HR: 'bpm', RR: 'per min', SpO2: '%'};
            state.patients = state.patients.map(p => p.patient_id !== id ? p : {
                ...p, vitals: [...p.vitals, ...body.map(r => ({diastolic: null, ...r, unit: units[r.name], timestamp: '2026-01-01T09:00:00+00:00'}))],
            });
            return answer(200, {});
        }],
        ['POST', /^\/patients\/([^/]+)\/items\/([^/]+)\/done$/, ([, id, item]) => {
            state.patients = state.patients.map(p => p.patient_id !== id ? p : {
                ...p, blockers: p.blockers.filter(b => b.item_id !== item),
            });
            return answer(200, {});
        }],
        ['DELETE', /^\/patients\/([^/]+)$/, ([, id]) => {
            state.patients = state.patients.filter(p => p.patient_id !== id);
            return answer(200, {status: 'discharged'});
        }],
        ['POST', /^\/chat$/, (_, body) => state.onChat ? state.onChat(body) : answer(200, {reply: `About ${body.patientId}`})],
    ];

    global.fetch = async (url, {method, headers, body}) => {
        const path = new URL(url).pathname;
        const sent = body && JSON.parse(body);
        state.calls.push({method, path, body: sent});
        if (state.isDown) throw new TypeError('Failed to fetch');
        if (path !== '/login' && (state.isExpired || headers.Authorization !== 'Bearer t')) {
            return answer(401, {detail: 'Please log in'});
        }
        const [, pattern, respond] = routes.find(([m, p]) => m === method && p.test(path));
        return respond(path.match(pattern), sent);
    };
    return state;
}
