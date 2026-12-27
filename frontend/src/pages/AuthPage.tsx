import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { z } from 'zod';

import { ErrorBanner, FormField } from '../components/ui';
import { useAuth } from '../services/auth';

const loginSchema = z.object({
  email: z.string().email('Enter a valid email address'),
  password: z
    .string()
    .min(8, 'Password must be at least 8 characters')
    .max(72, 'Password must be at most 72 characters'),
});
const registerSchema = loginSchema.extend({
  name: z.string().trim().min(1, 'Enter your name').max(100),
});
type FormValues = z.infer<typeof registerSchema>;

export function AuthPage({ mode }: { mode: 'login' | 'register' }) {
  const { user, login, register: signUp } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from ?? '/';
  const [error, setError] = useState<unknown>(null);
  const isRegister = mode === 'register';
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(isRegister ? registerSchema : loginSchema) as never,
    defaultValues: { name: '', email: '', password: '' },
  });

  if (user) return <Navigate to={from} replace />;

  const onSubmit = handleSubmit(async (v) => {
    setError(null);
    try {
      if (isRegister) await signUp(v.name, v.email, v.password);
      else await login(v.email, v.password);
      navigate(from, { replace: true });
    } catch (e) {
      setError(e);
    }
  });

  return (
    <div className="mx-auto mt-4 max-w-sm sm:mt-16">
      <div>
        <p className="eyebrow mb-4">{isRegister ? 'Get started' : 'Sign in'}</p>
        <h1>{isRegister ? 'Create your account' : 'Welcome back.'}</h1>
        <p className="mt-3 text-stone-500 dark:text-stone-400">
          {isRegister
            ? 'Practise structured mock interviews with evidence-based feedback.'
            : 'Log in to continue practising.'}
        </p>
        <form className="mt-10 space-y-7" onSubmit={onSubmit} noValidate>
          {isRegister && (
            <FormField label="Name" htmlFor="name" error={errors.name?.message}>
              <input id="name" className="input" autoComplete="name" {...register('name')} />
            </FormField>
          )}
          <FormField label="Email" htmlFor="email" error={errors.email?.message}>
            <input
              id="email"
              type="email"
              className="input"
              autoComplete="email"
              {...register('email')}
            />
          </FormField>
          <FormField
            label="Password"
            htmlFor="password"
            error={errors.password?.message}
            hint={isRegister ? '8–72 characters' : undefined}
          >
            <input
              id="password"
              type="password"
              className="input"
              autoComplete={isRegister ? 'new-password' : 'current-password'}
              {...register('password')}
            />
          </FormField>
          <ErrorBanner error={error} />
          <button type="submit" className="btn-primary w-full" disabled={isSubmitting}>
            {isSubmitting ? 'Please wait…' : isRegister ? 'Create account' : 'Log in'}
          </button>
        </form>
        <p className="muted mt-8">
          {isRegister ? (
            <>
              Already have an account?{' '}
              <Link className="font-medium text-brand-600" to="/login" state={location.state}>
                Log in
              </Link>
            </>
          ) : (
            <>
              New here?{' '}
              <Link className="font-medium text-brand-600" to="/register" state={location.state}>
                Create an account
              </Link>
            </>
          )}
        </p>
      </div>
    </div>
  );
}
