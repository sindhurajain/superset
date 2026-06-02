/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements.  See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership.  The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License.  You may obtain a copy of the License at
 *
 *   http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied.  See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */

import { Page, APIResponse } from '@playwright/test';
import { apiGet, apiPost, apiDelete, ApiRequestOptions } from './requests';

/**
 * Endpoints use the dashboard resource path since embedded configuration
 * is managed as a sub-resource of dashboards.
 */
export const ENDPOINTS = {
  DASHBOARD: 'api/v1/dashboard/',
  EMBEDDED_DASHBOARD: 'api/v1/embedded_dashboard/',
} as const;

/**
 * Payload for setting (creating/updating) an embedded dashboard configuration.
 * Maps to EmbeddedDashboardConfigSchema on the backend.
 */
export interface EmbeddedConfigPayload {
  allowed_domains: string[];
}

/**
 * Response shape returned by the embedded dashboard GET endpoints.
 * Maps to EmbeddedDashboardResponseSchema on the backend.
 */
export interface EmbeddedDashboardResult {
  uuid: string;
  allowed_domains: string[];
  dashboard_id: string;
  changed_on: string;
}

/**
 * GET the embedded configuration for a dashboard.
 * @param page - Playwright page instance (provides authentication context)
 * @param idOrSlug - Dashboard ID or slug
 * @param options - Optional request options
 * @returns API response with the embedded configuration
 */
export async function apiGetEmbeddedDashboard(
  page: Page,
  idOrSlug: number | string,
  options?: ApiRequestOptions,
): Promise<APIResponse> {
  return apiGet(
    page,
    `${ENDPOINTS.DASHBOARD}${idOrSlug}/embedded`,
    options,
  );
}

/**
 * POST/PUT to set the embedded configuration for a dashboard.
 * @param page - Playwright page instance (provides authentication context)
 * @param idOrSlug - Dashboard ID or slug
 * @param config - Embedded configuration payload
 * @param options - Optional request options
 * @returns API response with the new embedded configuration
 */
export async function apiSetEmbeddedDashboard(
  page: Page,
  idOrSlug: number | string,
  config: EmbeddedConfigPayload,
  options?: ApiRequestOptions,
): Promise<APIResponse> {
  return apiPost(
    page,
    `${ENDPOINTS.DASHBOARD}${idOrSlug}/embedded`,
    config,
    options,
  );
}

/**
 * DELETE the embedded configuration for a dashboard.
 * @param page - Playwright page instance (provides authentication context)
 * @param idOrSlug - Dashboard ID or slug
 * @param options - Optional request options
 * @returns API response confirming deletion
 */
export async function apiDeleteEmbeddedDashboard(
  page: Page,
  idOrSlug: number | string,
  options?: ApiRequestOptions,
): Promise<APIResponse> {
  return apiDelete(
    page,
    `${ENDPOINTS.DASHBOARD}${idOrSlug}/embedded`,
    options,
  );
}

/**
 * GET an embedded dashboard directly by its UUID.
 * Uses the standalone embedded_dashboard resource endpoint.
 * @param page - Playwright page instance (provides authentication context)
 * @param uuid - The embedded configuration UUID
 * @param options - Optional request options
 * @returns API response with the embedded dashboard configuration
 */
export async function apiGetEmbeddedByUuid(
  page: Page,
  uuid: string,
  options?: ApiRequestOptions,
): Promise<APIResponse> {
  return apiGet(page, `${ENDPOINTS.EMBEDDED_DASHBOARD}${uuid}`, options);
}
