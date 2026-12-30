'use strict';

// Local matches do not publish season standings, offerings or achievements.
// Echo query keys only. A missing personal record must stay absent on the wire.
function rankingQuery({app,request}) {
 const {seasonId='',sheetId='',contentId='',periodIndex=0,characterClass=''}=request;
 return {result:app.generic.SUCCESS,seasonId,sheetId,contentId,periodIndex,characterClass,allRowCount:0};
}

function religionQuery({app,request}) {
 return {result:app.generic.SUCCESS,seasonId:request.seasonId??''};
}

module.exports={
 C2S_RANKING_INFO_REQ({app}) {
  const now=new Date(app.store.clock()).toISOString();
  return {rankingInfos:[],currentDate:now.slice(0,10),currentTime:now.slice(11,19)};
 },
 C2S_RANKING_RANGE_REQ(input) {
  const {startIndex=0,endIndex=0}=input.request;
  return {...rankingQuery(input),startIndex,endIndex,records:[]};
 },
 C2S_RANKING_CHARACTER_REQ:rankingQuery,
 C2S_RANKING_AP_CONFIG_REQ({request}) {
  const {seasonId='',sheetId='',dungeonIdTag=''}=request;
  return {seasonId,sheetId,dungeonIdTag,apRecords:[],efRecords:[]};
 },
 C2S_RELIGION_GET_SEASON_INFO_REQ({app}) {
  return {result:app.generic.SUCCESS,data:[],currentSeasonIds:[]};
 },
 C2S_RELIGION_LIST_REQ(input) {
  return {...religionQuery(input),religionInfo:[]};
 },
 C2S_RELIGION_RANKING_LIST_REQ(input) {
  return {...religionQuery(input),religionId:input.request.religionId??'',list:[]};
 },
 C2S_RELIGION_PERSONAL_RANKING_REQ:religionQuery,
 C2S_RELIGION_KILL_COUNT_LIST_REQ(input) {
  return {...religionQuery(input),religionKillData:[]};
 },
 C2S_RELIGION_REWARD_LIST_REQ(input) {
  return {...religionQuery(input),accountSeasonTotalOffering:0,data:[]};
 },
 // CHECK lists eligible IDs for a season. GET takes an offeringRewardId and claims it.
 C2S_RELIGION_REWARD_CHECK_REQ(input) {
  return {...religionQuery(input),data:[]};
 },
 C2S_ACHIEVEMENTS_LIST_REQ({app}) {
  // Asset names alone do not establish valid achievement IDs or a progress total.
  return {result:app.generic.SUCCESS,completedAchievements:[],uncompletedUpdatedAchievements:[],invalidAchievementIds:[]};
 }
};
