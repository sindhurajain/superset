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
import {
  apiGet,
  apiPost,
  apiPut,
  apiDelete,
  ApiRequestOptions,
} from './requests';

export const ENDPOINTS = {
  DASHBOARD_EMBEDDED: 'api/v1/dashboard/',
  EMBEDDED_DASHBOARD: 'api/v1/embedded_dashboard/',
} as const;

/**
 * TypeScript interface for embedded dashboard configuration payload.
 * Maps to EmbeddedDashboardConfigSchema.
 */
export interface EmbeddedDashboardConfigPayload {
  allowed_domains: string[];
}

/**
 * TypeScript interface for embedded dashboard API response.
 * Maps to EmbeddedDashboardResponseSchema.
 */
export interface EmbeddedDashboardResult {
  uuid: string;
  allowed_domains: string[];
  dashboard_id: string;
  changed_on: string;
}

/**
 * GET request to fetch a dashboard's embedded configuration.
 * @param page - Playwright page instance (provides authentication context)
 * @param idOrSlug - Dashboard ID or slug
 * @param options - Optional request options
 * @returns API response with embedded dashboard config
 */
export async function apiGetEmbeddedDashboard(
  page: Page,
  idOrSlug: string | number,
  options?: ApiRequestOptions,
): Promise<APIResponse> {
  return apiGet(page, `${ENDPOINTS.DASHBOARD_EMBEDDED}${idOrSlug}/embedded`, options);
}

/**
 * POST request to set a dashboard's embedded configuration.
 * @param page - Playwright page instance (provides authentication context)
 * @param idOrSlug - Dashboard ID or slug
 * @param requestBody - Embedded configuration with allowed_domains
 * @param options - Optional request options
 * @returns API response from setting embedded config
 */
export async function apiPostEmbeddedDashboard(
  page: Page,
  idOrSlug: string | number,
  requestBody: EmbeddedDashboardConfigPayload,
  options?: ApiRequestOptions,
): Promise<APIResponse> {
  return apiPost(
    page,
    `${ENDPOINTS.DASHBOARD_EMBEDDED}${idOrSlug}/embedded`,
    requestBody,
    options,
  );
}

/**
 * PUT request to update a dashboard's embedded configuration.
 * @param page - Playwright page instance (provides authentication context)
 * @param idOrSlug - Dashboard ID or slug
 * @param requestBody - Embedded configuration with allowed_domains
 * @param options - Optional request options
 * @returns API response from updating embedded config
 */
export async function apiPutEmbeddedDashboard(
  page: Page,
  idOrSlug: string | number,
  requestBody: EmbeddedDashboardConfigPayload,
  options?: ApiRequestOptions,
): Promise<APIResponse> {
  return apiPut(
    page,
    `${ENDPOINTS.DASHBOARD_EMBEDDED}${idOrSlug}/embedded`,
    requestBody,
    options,
  );
}

/**
 * DELETE request to remove a dashboard's embedded configuration.
 * @param page - Playwright page instance (provides authentication context)
 * @param idOrSlug - Dashboard ID or slug
 * @param options - Optional request options
 * @returns API response from deleting embedded config
 */
export async function apiDeleteEmbeddedDashboard(
  page: Page,
  idOrSlug: string | number,
  options?: ApiRequestOptions,
): Promise<APIResponse> {
  return apiDelete(page, `${ENDPOINTS.DASHBOARD_EMBEDDED}${idOrSlug}/embedded`, options);
}

/**
 * GET request to fetch an embedded dashboard by its UUID.
 * Uses the standalone embedded_dashboard endpoint.
 * @param page - Playwright page instance (provides authentication context)
 * @param uuid - The embedded configuration UUID
 * @param options - Optional request options
 * @returns API response with embedded dashboard details
 */
export async function apiGetEmbeddedDashboardByUuid(
  page: Page,
  uuid: string,
  options?: ApiRequestOptions,
): Promise<APIResponse> {
  return apiGet(page, `${ENDPOINTS.EMBEDDED_DASHBOARD}${uuid}`, options);
}
