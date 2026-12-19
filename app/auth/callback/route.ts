import { NextResponse, type NextRequest } from "next/server";
import { createServerClient } from "@supabase/ssr";

type CookieToSet = {
  name: string;
  value: string;
  options?: any;
};

export async function GET(request: NextRequest) {
  const url = new URL(request.url);
  const code = url.searchParams.get("code");
  const requestedRole = url.searchParams.get("role") === "provider" ? "provider" : "customer";
  const origin = url.origin;

  if (!code) return NextResponse.redirect(new URL("/?auth=error", origin));

  const response = NextResponse.redirect(new URL("/?auth=success", origin));
  const supabase = createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookies: {
        getAll() {
          return request.cookies.getAll();
        },
        setAll(cookies: CookieToSet[]) {
          cookies.forEach(({ name, value, options }) => {
            request.cookies.set(name, value);
            response.cookies.set(name, value, options);
          });
        },
      },
    },
  );

  const { error } = await supabase.auth.exchangeCodeForSession(code);
  if (error) return NextResponse.redirect(new URL("/?auth=error", origin));

  const { data: role, error: roleError } = await supabase.rpc("ensure_my_profile", {
    requested_role: requestedRole,
  });

  if (roleError || role !== requestedRole) {
    await supabase.auth.signOut();
    return NextResponse.redirect(new URL("/?auth=role-mismatch", origin));
  }

  return response;
}
