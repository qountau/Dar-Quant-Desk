import { defineFeature, featurePage } from "@/app/featureModule";

export default defineFeature({
  meta: {
    route: "/broker-fleet",
    label: "Broker Fleet",
    icon: "⌘",
    section: "OPERATIONS",
    legacyTab: "tab-broker-fleet",
  },
  lazy: featurePage(() => import("./ui/BrokerFleetPage")),
});
