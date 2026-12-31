import {act, render, screen, waitFor, within} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from './App';
import {startFakeServer} from './testing/fakeServer';

let server;

beforeEach(() => {
    localStorage.clear();
    server = startFakeServer();
});

const openAt = (path) => {
    localStorage.setItem('session', JSON.stringify({token: 't', user: {username: 'doctor1', name: 'Dr. Test'}}));
    window.history.pushState({}, '', path);
    render(<App/>);
};

const lastCall = (method, path) => server.calls.filter(c => c.method === method && c.path === path).at(-1);

const logIn = async (password) => {
    window.history.pushState({}, '', '/');
    render(<App/>);
    userEvent.type(screen.getByLabelText('Username'), 'doctor1');
    userEvent.type(screen.getByLabelText('Password'), password);
    userEvent.click(screen.getByRole('button', {name: 'Log in'}));
};

describe('signing in', () => {
    test('the right password opens the home page, and the password is not kept', async () => {
        await logIn('right');
        expect(await screen.findByText('Services')).toBeInTheDocument();
        expect(screen.getByText(/Dr\. Test/)).toBeInTheDocument();
        expect(JSON.stringify({...localStorage})).not.toContain('right');
    });

    test('a wrong password says so', async () => {
        await logIn('wrong');
        expect(await screen.findByText('Invalid username or password')).toBeInTheDocument();
        expect(screen.getByRole('button', {name: 'Log in'})).toBeEnabled();
    });

    test('a server that is off says so', async () => {
        server.isDown = true;
        await logIn('right');
        expect(await screen.findByText(/Can't reach the server/)).toBeInTheDocument();
    });

    test('logging out goes back to the login page', async () => {
        openAt('/');
        userEvent.click(screen.getByRole('button', {name: 'Log out'}));
        expect(await screen.findByLabelText('Password')).toBeInTheDocument();
        expect(localStorage.getItem('session')).toBeNull();
    });

    test('a session that ended goes back to the login page', async () => {
        server.isExpired = true;
        openAt('/statistics');
        expect(await screen.findByLabelText('Password')).toBeInTheDocument();
    });
});

describe('home page', () => {
    test.each([
        ['Patient Status', 'Patient Details & Chat'],
        ['Staff Overview', 'Dr. Cohen'],
        ['Hospital Stats', '2 of 10'],
        ['Discharge Center', 'Ready to go home (1)'],
    ])('%s opens a page with content', async (card, content) => {
        openAt('/');
        userEvent.click(screen.getByText(card));
        expect((await screen.findAllByText(content))[0]).toBeInTheDocument();
    });

    test('an unknown address goes home', () => {
        openAt('/nothing-here');
        expect(screen.getByText('Services')).toBeInTheDocument();
    });
});

describe('patients', () => {
    test('urgent patients come first', async () => {
        openAt('/patients-status');
        await screen.findByText('Dana Levi');
        const names = screen.getAllByRole('row').slice(1).map(row => within(row).getAllByRole('cell')[1].textContent);
        expect(names).toEqual(['Omer Katz', 'Dana Levi']);
    });

    test('vitals are the ones of the chosen patient', async () => {
        openAt('/patients-status');
        userEvent.click(await screen.findByText('Omer Katz'));
        userEvent.click(screen.getByRole('button', {name: 'Vitals'}));
        expect(screen.getByText('150/95')).toBeInTheDocument();
        expect(screen.getByText('86')).toBeInTheDocument();
        expect(screen.getByText('Low, falling')).toBeInTheDocument();
        expect(await screen.findByText('Normal 94% or more')).toBeInTheDocument();
        userEvent.click(screen.getByText('Dana Levi'));
        expect(screen.getByText('110/70')).toBeInTheDocument();
        expect(screen.queryByText('150/95')).not.toBeInTheDocument();
        expect(screen.queryByText(/^(High|Low|Lower number|Upper (high|low))\b(?! blood)/)).not.toBeInTheDocument();
    });

    test('a monitored patient gets a line, and it never stays for the next patient', async () => {
        openAt('/patients-status?patient=P-2');
        userEvent.click(await screen.findByRole('button', {name: 'Vitals'}));
        const heartLine = () => screen.getByRole('img', {name: 'Heart rate, 24 hours'}).querySelector('.monitor-line').getAttribute('d');
        await waitFor(() => expect(heartLine()).toMatch(/^M.*L.*M/)); // the gap lifts the line
        userEvent.click(screen.getByText('Dana Levi'));
        expect(heartLine()).toBe('');
        expect(screen.getByRole('img', {name: 'Heart rate, 24 hours'}).querySelectorAll('circle')).toHaveLength(1);
    });

    test('vitals still show when the monitor recording can\'t be read', async () => {
        server.isMonitorDown = true;
        openAt('/patients-status?patient=P-2');
        userEvent.click(await screen.findByRole('button', {name: 'Vitals'}));
        await waitFor(() => expect(lastCall('GET', '/patients/P-2/monitor')).toBeDefined());
        expect(screen.getByText('150/95')).toBeInTheDocument();
    });

    test('new readings are saved and shown', async () => {
        openAt('/patients-status?patient=P-1');
        userEvent.click(await screen.findByRole('button', {name: 'Vitals'}));
        const save = screen.getByRole('button', {name: 'Save readings'});
        expect(save).toBeDisabled();
        userEvent.type(screen.getByLabelText('Heart rate'), '88');
        userEvent.type(screen.getByLabelText('Breathing rate'), '18');
        userEvent.click(save);
        expect(await screen.findByText('88')).toBeInTheDocument();
        expect(screen.getByRole('img', {name: 'Heart rate, 24 hours'}).querySelectorAll('circle')).toHaveLength(2);
        expect(lastCall('POST', '/patients/P-1/vitals').body).toEqual([{name: 'HR', value: 88}, {name: 'RR', value: 18}]);
        expect(screen.getByLabelText('Heart rate')).toHaveValue(null);
    });

    test('allergies that nobody recorded are not called "none"', async () => {
        openAt('/patients-status?patient=P-1');
        userEvent.click(await screen.findByRole('button', {name: 'Medical Record'}));
        expect(screen.getByText('Not recorded.')).toBeInTheDocument();
        expect(screen.queryByText('No known allergies.')).not.toBeInTheDocument();
        userEvent.click(screen.getByText('Omer Katz'));
        expect(screen.getByText('Penicillin')).toBeInTheDocument();
    });

    test('the page stays open while it refreshes, also when the server goes down', async () => {
        jest.useFakeTimers();
        try {
            openAt('/patients-status?patient=P-1');
            userEvent.type(await screen.findByLabelText('Your message'), ' Thanks');
            server.isDown = true;
            await act(async () => {
                jest.advanceTimersByTime(15000);
            });
            expect(screen.getByLabelText('Your message').value).toMatch(/Thanks$/);
            expect(screen.getByRole('alert')).toHaveTextContent("Can't reach the server");
        } finally {
            jest.useRealTimers();
        }
    });
});

describe('assistant', () => {
    test('sends the question with the conversation and the language', async () => {
        openAt('/patients-status?patient=P-1');
        userEvent.click(await screen.findByRole('button', {name: 'Send'}));
        expect(await screen.findByText('About P-1')).toBeInTheDocument();
        userEvent.click(screen.getByRole('button', {name: 'The assistant answers in English'}));
        userEvent.type(screen.getByLabelText('Your message'), 'And now?{enter}');
        await waitFor(() => expect(lastCall('POST', '/chat').body).toEqual({
            patientId: 'P-1', message: 'And now?', language: 'hebrew',
            history: [
                {role: 'user', text: "What's the patient's vitals, information and clinical summary?"},
                {role: 'assistant', text: 'About P-1'},
            ],
        }));
    });

    test('a late answer stays with the patient it is about', async () => {
        let finish;
        server.onChat = () => new Promise(resolve => {
            finish = () => resolve({ok: true, status: 200, json: async () => ({reply: 'Late answer about Dana'})});
        });
        openAt('/patients-status?patient=P-1');
        userEvent.click(await screen.findByRole('button', {name: 'Send'}));
        userEvent.click(screen.getByText('Omer Katz'));
        await act(async () => finish());
        expect(screen.queryByText('Late answer about Dana')).not.toBeInTheDocument();
        userEvent.click(screen.getByText('Dana Levi'));
        expect(screen.getByText('Late answer about Dana')).toBeInTheDocument();
    });

    test('a problem with the AI is shown in the chat', async () => {
        server.onChat = () => ({ok: false, status: 503, json: async () => ({detail: "Can't reach Ollama."})});
        openAt('/patients-status?patient=P-1');
        userEvent.click(await screen.findByRole('button', {name: 'Send'}));
        expect(await screen.findByText("Can't reach Ollama.")).toBeInTheDocument();
    });
});

describe('discharge center', () => {
    test('a patient goes home only after a second click', async () => {
        openAt('/discharge');
        userEvent.click(await screen.findByRole('button', {name: 'Discharge'}));
        expect(lastCall('DELETE', '/patients/P-1')).toBeUndefined();
        userEvent.click(screen.getByRole('button', {name: 'Confirm discharge'}));
        expect(await screen.findByText('Nobody is ready right now.')).toBeInTheDocument();
        expect(lastCall('DELETE', '/patients/P-1')).toBeDefined();
    });

    test('a finished item leaves the list', async () => {
        openAt('/discharge');
        userEvent.click(await screen.findByRole('button', {name: 'Mark done: Blood test, Omer Katz'}));
        await waitFor(() => expect(screen.queryByText(/Blood test/)).not.toBeInTheDocument());
        expect(screen.getByText(/Oxygen \(SpO2\) is 86%/)).toBeInTheDocument();
    });
});

test('a notification opens its patient, and opening the list marks it as read', async () => {
    openAt('/');
    userEvent.click(await screen.findByRole('button', {name: 'Notifications, 1 new'}));
    userEvent.click(await screen.findByText('Needs attention: Oxygen (SpO2) 86%'));
    expect(await screen.findByText(/assistant about Omer Katz/)).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Notifications'})).toBeInTheDocument();
});
