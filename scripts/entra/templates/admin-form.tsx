/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { isEmpty } from "lodash-es";
// plane internal packages
import { API_BASE_URL } from "@plane/constants";
import type { IFormattedInstanceConfiguration, TInstanceMicrosoftAuthenticationConfigurationKeys } from "@plane/types";
// components
import { OAuthProviderForm } from "@/components/authentication/oauth-provider-form";
import { CodeBlock } from "@/components/common/code-block";
import type { TControllerInputFormField } from "@/components/common/controller-input";
import type { TControllerSwitchFormField } from "@/components/common/controller-switch";
import type { TCopyField } from "@/components/common/copy-field";
// hooks
import { useOAuthProviderConfigForm } from "@/hooks/use-oauth-provider-config-form";

type Props = {
  config: IFormattedInstanceConfiguration;
};

type MicrosoftConfigFormValues = Record<TInstanceMicrosoftAuthenticationConfigurationKeys, string>;

const MICROSOFT_FORM_SWITCH_FIELD: TControllerSwitchFormField<MicrosoftConfigFormValues> = {
  name: "ENABLE_MICROSOFT_SYNC",
  label: "Microsoft",
};

export function InstanceMicrosoftConfigForm(props: Props) {
  const { config } = props;
  // form data
  const {
    control,
    formState: { errors },
    onSave,
  } = useOAuthProviderConfigForm<MicrosoftConfigFormValues>("Microsoft", {
    MICROSOFT_CLIENT_ID: config["MICROSOFT_CLIENT_ID"],
    MICROSOFT_CLIENT_SECRET: config["MICROSOFT_CLIENT_SECRET"],
    MICROSOFT_TENANT_ID: config["MICROSOFT_TENANT_ID"],
    ENABLE_MICROSOFT_SYNC: config["ENABLE_MICROSOFT_SYNC"] || "0",
  });

  const originURL = !isEmpty(API_BASE_URL) ? API_BASE_URL : typeof window !== "undefined" ? window.location.origin : "";

  const MICROSOFT_FORM_FIELDS: TControllerInputFormField<MicrosoftConfigFormValues>[] = [
    {
      key: "MICROSOFT_CLIENT_ID",
      type: "text",
      label: "Client ID",
      description: (
        <>
          Your client (application) ID lives in your{" "}
          <a
            href="https://portal.azure.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade"
            target="_blank"
            className="text-accent-primary hover:underline"
            rel="noreferrer"
          >
            Microsoft Entra ID app registration.
          </a>
        </>
      ),
      placeholder: "c2e5c1f0-6b3a-4b7e-9c2e-8f1a2b3c4d5e",
      error: Boolean(errors.MICROSOFT_CLIENT_ID),
      required: true,
    },
    {
      key: "MICROSOFT_CLIENT_SECRET",
      type: "password",
      label: "Client secret",
      description: (
        <>
          Create a client secret under <CodeBlock darkerShade>Certificates &amp; secrets</CodeBlock> in your Azure App
          Registration.
        </>
      ),
      placeholder: "8Q~1a2B3c4D5e6F7g8H9i0J1k2L3m4N5o6P7q",
      error: Boolean(errors.MICROSOFT_CLIENT_SECRET),
      required: true,
    },
    {
      key: "MICROSOFT_TENANT_ID",
      type: "text",
      label: "Tenant ID",
      description: <>Your Entra directory (tenant) GUID. Single-tenant GUID is enforced.</>,
      placeholder: "9e8d7c6b-5a4f-3e2d-1c0b-a9b8c7d6e5f4",
      error: Boolean(errors.MICROSOFT_TENANT_ID),
      required: true,
    },
  ];

  const MICROSOFT_SERVICE_DETAILS: TCopyField[] = [
    {
      key: "Callback_URI",
      label: "Callback URI",
      url: `${originURL}/auth/microsoft/callback/`,
      description: (
        <>
          We will auto-generate this. Paste this into your <CodeBlock darkerShade>Redirect URIs</CodeBlock> field in{" "}
          <a
            href="https://portal.azure.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade"
            target="_blank"
            className="text-accent-primary hover:underline"
            rel="noreferrer"
            aria-label="Azure Portal app registrations"
          >
            Azure App Registrations.
          </a>
        </>
      ),
    },
  ];

  return (
    <OAuthProviderForm
      providerName="Microsoft"
      control={control}
      formFields={MICROSOFT_FORM_FIELDS}
      switchField={MICROSOFT_FORM_SWITCH_FIELD}
      onSave={onSave}
      serviceDetails={MICROSOFT_SERVICE_DETAILS}
    />
  );
}
