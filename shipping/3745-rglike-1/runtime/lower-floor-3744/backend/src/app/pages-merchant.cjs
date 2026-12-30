'use strict';

// Match the merchant IDs advertised by MERCHANT_LIST. A single empty stock
// response uses the same zero loop flag as the existing buyback directory.
function advertised(app, merchantId) {
  return app.merchantAssets.some(id => merchantId === 'DesignDataMerchant:' + id);
}

module.exports = {
  C2S_MERCHANT_SERVICE_MINDWIPE_INFO_REQ() {
    return {remainResetTimeMS: 0, canReRoll: 0, resetTermMS: 0};
  },
  C2S_MERCHANT_RECOVERY_LIST_REQ() {
    return {infos: []};
  },
  C2S_MERCHANT_RECOVERY_CHECK_REQ() {
    return {recoveryFlag: 0};
  },

  // The character's live equipment and creation snapshot are separate from
  // the Squire catalogue, saved base outfit and alternate gear sets.
  C2S_MERCHANT_BASE_GEAR_LIST_REQ({app, request}) {
    const available = request.merchantId === 'DesignDataMerchant:Id_Merchant_Squire'
      && advertised(app, request.merchantId);
    return {
      result: available ? app.generic.SUCCESS : app.generic.FAIL_MERCHANT_SQUIRE_NOT_FOUND_MERCHANT_ID,
      loopMessageFlag: 0, baseGears: []
    };
  },
  C2S_MERCHANT_BASE_GEAR_SET_REQ() {
    return {equipBaseGears: []};
  },
  C2S_MERCHANT_GEAR_SET_LIST_REQ() {
    return {gearSets: []};
  },
  C2S_MERCHANT_REWARD_ITEM_LIST_REQ({app, request}) {
    return {
      result: advertised(app, request.merchantId) ? app.generic.SUCCESS : app.generic.FAIL_MERCHANT_NO_OPEN,
      loopMessageFlag: 0, stockList: []
    };
  },

  // Delivery parcels have their own parcelIndex. Express tickets belong only
  // to MERCHANT_EXPRESS_LIST/BUY. There is no local delivery parcel ledger.
  C2S_MERCHANT_DELIVERY_PARCEL_LIST_REQ({request}) {
    return {infos: [], pageIndex: Math.max(0, request.pageIndex ?? 0), pageMax: 0};
  },
  C2S_MERCHANT_DELIVERY_CHECK_PARCEL_REQ({app}) {
    return {result: app.generic.FAIL_DELIVERY_ERROR_NOT_FOUND_PARCEL};
  },
  C2S_WORKSHOP_REWARD_SERVICE_ITEM_LIST_REQ({app, request}) {
    const workshopId = request.workshopId ?? '';
    return {result: workshopId ? app.generic.SUCCESS : app.generic.FAIL_GENERAL, workshopId, rewards: []};
  }
};
