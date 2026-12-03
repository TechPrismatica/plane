/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import Link from "next/link";
// icons
import { PreferencesOutline } from "@makeplane/propel/icons";
// plane internal packages
import { AnchorButton } from "@makeplane/propel/components/anchor-button";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { Switch } from "@makeplane/propel/components/switch";
import type { TInstanceAuthenticationMethodKeys } from "@plane/types";
// hooks
import { useInstance } from "@/hooks/store";

type Props = {
  disabled: boolean;
  updateConfig: (key: TInstanceAuthenticationMethodKeys, value: string) => void;
};

export const MicrosoftConfiguration = observer(function MicrosoftConfiguration(props: Props) {
  const { disabled, updateConfig } = props;
  // store
  const { formattedConfig } = useInstance();
  // derived values
  const enableMicrosoftConfig = formattedConfig?.IS_MICROSOFT_ENABLED ?? "";
  const isMicrosoftConfigured =
    !!formattedConfig?.MICROSOFT_CLIENT_ID &&
    !!formattedConfig?.MICROSOFT_CLIENT_SECRET &&
    !!formattedConfig?.MICROSOFT_TENANT_ID;

  return (
    <>
      {isMicrosoftConfigured ? (
        <div className="flex items-center gap-4">
          <AnchorButton variant="primary" size="sm" render={<Link href="/authentication/microsoft" />} label="Edit" />
          <Switch
            checked={Boolean(parseInt(enableMicrosoftConfig))}
            onCheckedChange={() => {
              Boolean(parseInt(enableMicrosoftConfig)) === true
                ? updateConfig("IS_MICROSOFT_ENABLED", "0")
                : updateConfig("IS_MICROSOFT_ENABLED", "1");
            }}
            size="sm"
            aria-label="Enable Microsoft"
            disabled={disabled}
          />
        </div>
      ) : (
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          nativeButton={false}
          render={<Link href="/authentication/microsoft" />}
          icon={<Icon icon={PreferencesOutline} tint="tertiary" />}
          label="Configure"
        />
      )}
    </>
  );
});
