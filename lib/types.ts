export type Provider = {
  id: string; display_name: string; business_name: string | null; locality: string | null; city: string | null;
  bio: string | null; years_experience: number | null; is_verified: boolean; phone_public: string | null;
  whatsapp_public: string | null; average_rating: number | null; review_count: number;
  provider_services?: { service_name: string; category_name: string }[];
};
