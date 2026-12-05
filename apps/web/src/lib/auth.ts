import { apiFetch, storeTokens } from "@/lib/api-client";

type LoginResponse = {
  access_token: string;
  refresh_token: string;
  expires_in: number;
};

export async function login(email: string, password: string): Promise<void> {
  const tokens = await apiFetch<LoginResponse>(
    "/auth/login",
    { method: "POST", body: JSON.stringify({ email, password }) },
    false,
  );
  storeTokens(tokens);
}

export async function register(input: {
  email: string;
  password: string;
  full_name: string;
  timezone: string;
}): Promise<void> {
  await apiFetch(
    "/auth/register",
    { method: "POST", body: JSON.stringify(input) },
    false,
  );
  await login(input.email, input.password);
}