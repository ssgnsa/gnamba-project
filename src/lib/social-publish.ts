/**
 * Client mince pour la publication sur les réseaux sociaux.
 *
 * Les tokens tiers (Meta, LinkedIn, X, Telegram) restent côté serveur.
 * Ce module appelle POST /api/v1/social/publish protégé par
 * require_permission("social", "publish") — aucun token ne circule
 * dans le bundle frontend.
 */

import { apiClient } from "@/api/client";

export interface SocialPublishResult {
  success: boolean;
  postId?: string;
  messageId?: string;
  error?: string;
}

export interface SocialPublishResponse {
  success: boolean;
  results: Record<string, SocialPublishResult>;
}

export interface SocialPublishRequest {
  topic: string;
  platforms: string[];
  context?: string;
  scheduleAt?: string;
}

/**
 * Publie du contenu sur les plateformes demandées via l'API backend protégée.
 * Aucun token tiers n'est manipulé côté client.
 */
export async function generateAndPublish(
  request: SocialPublishRequest,
): Promise<SocialPublishResponse> {
  const response = await apiClient.request<SocialPublishResponse>(
    "/social/publish",
    {
      method: "POST",
      body: JSON.stringify(request),
      headers: { "Content-Type": "application/json" },
    },
  );
  if (response.error) throw new Error(response.error);
  return response.data!;
}

/**
 * Traite les posts programmés (appelé côté backend uniquement).
 * Gardé pour compatibilité d'interface ; ne fait rien côté client.
 */
export async function processScheduledPosts(): Promise<{
  published: number;
  failed: number;
}> {
  return { published: 0, failed: 0 };
}

export default { generateAndPublish, processScheduledPosts };
