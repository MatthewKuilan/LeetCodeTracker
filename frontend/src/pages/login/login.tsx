import { useRef, useState, type SubmitEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { apiRequest } from "../../api";
import styles from './login.module.css'

interface UserLogin {
    email: string
    password: string
}

export default function Login() {

    const [searchParams, setSearchParams] = useSearchParams();
    const navigate = useNavigate();
    const { refreshUser } = useAuth();

    // Reads the mode from URL search params
    const mode = searchParams.get('mode') === 'signup' ? 'signup' : 'login';
    const isSignup = mode === 'signup';

    const [email, setEmail] = useState('')
    const [password, setPassword] = useState('')
    const [error, setError] = useState('')
    const [submitting, setSubmitting] = useState(false)
    const submittingRef = useRef(false)

    const handleSubmit = async (e: SubmitEvent<HTMLFormElement>) => {
        e.preventDefault();
        if (submittingRef.current) return;
        submittingRef.current = true;
        setSubmitting(true);
        setError('');

        const credentials: UserLogin = {email, password}

        try {
            if (isSignup) {
                await apiRequest("/api/signup", {
                    method: "POST",
                    body: JSON.stringify(credentials),
                });
            }
            
            // Automatically log in the user (runs directly on login mode or right after successful signup)
            await apiRequest("/api/login", {
                method: "POST",
                body: JSON.stringify(credentials), 
            });

            const currentUser = await refreshUser();
            if (!currentUser) {
                throw new Error('Login succeeded, but the session could not be verified');
            }

            navigate('/dashboard');

        } catch (error) {
            setError(error instanceof Error ? error.message : 'Authentication failed');
        } finally {
            submittingRef.current = false;
            setSubmitting(false);
        }
    };

    const toggleMode = () => {
        // updates the URL query without page reload
        setSearchParams({ mode: isSignup ? 'login' : 'signup' });
    }

    return (
        <form onSubmit={handleSubmit} className={styles.formContainer}>
            <header className={styles.formHeader}>
                <p className={styles.brandName}>LeetCode Tracker</p>
                <h2>{isSignup ? 'Create an Account' : 'Welcome Back'}</h2>
            </header>
            {error && <p className={styles.error} role="alert">{error}</p>}
            <label className={styles.inputField}>
                Email
                <input
                    type='email'
                    value={email}
                    onChange={e => setEmail(e.target.value)}
                    placeholder='you@example.com'
                    required
                />
            </label>
            <label className={styles.inputField}>
                Password
                <input
                    type='password'
                    value={password}
                    onChange={e => setPassword(e.target.value)}
                    placeholder='*********'
                    required
                    minLength={isSignup ? 8 : undefined}
                />
            </label>
            <button type='submit' className={styles.submitButton} disabled={submitting}>
                {submitting ? 'Please wait…' : isSignup ? 'Sign Up' : "Log In"}
            </button>

            <button
                type='button'
                disabled={submitting}
                onClick={toggleMode}
                className={styles.toggleButton}
            >
                {isSignup 
                    ? 'Already have an account? Log In'
                    : "Don't have an account? Sign Up"}
            </button>
        </form>
    );
}
