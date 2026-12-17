import { useRef, useState, type SubmitEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { API_BASE_URL } from "../../api";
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
                const signupResponse = await fetch(`${API_BASE_URL}/api/signup`, {
                    method: "POST",
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(credentials),
                });

                const signupData = await signupResponse.json();

                if (!signupResponse.ok) {
                    throw new Error(signupData.detail || 'Something went wrong during signup');
                }
            }
            
            // Automatically log in the user (runs directly on login mode or right after successful signup)
            const loginResponse = await fetch(`${API_BASE_URL}/api/login`, {
                method: "POST",
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(credentials), 
                credentials: 'include',
            });

            const loginData = await loginResponse.json();  
            
            if (!loginResponse.ok) {
                throw new Error(loginData.detail || 'Something went wrong during login');
            }

            const currentUser = await refreshUser();
            if (!currentUser) {
                throw new Error('Login succeeded, but the session could not be verified');
            }

            navigate('/problems');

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
            <h2>{isSignup ? 'Create an Account' : 'Welcome Back'}</h2>
            {error && <p role="alert">{error}</p>}
            <input 
                type='email'
                value={email}
                onChange={e => setEmail(e.target.value)}
                placeholder='you@example.com'
                required
            />
            <input
                type='password'
                value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder='*********'
                required
                minLength={isSignup ? 8 : undefined}
                />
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
