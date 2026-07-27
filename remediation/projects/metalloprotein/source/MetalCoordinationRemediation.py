
import filecmp,json,multiprocessing,os,shutil,sys,time,traceback

from rcsb.utils.multiproc.MultiProcUtil import MultiProcUtil
from wwpdb.io.locator.PathInfo import PathInfo
from wwpdb.utils.config.ConfigInfo import ConfigInfo
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon, ConfigInfoAppCc
from wwpdb.utils.dp.RcsbDpUtility import RcsbDpUtility
from wwpdb.utils.session.WebRequest import InputRequest

class MetalCoordinationProcess(object):
    """ Class for metal coordination remediation project
    """
    def __init__(self, siteId=None, verbose=False, log=sys.stderr):
        """
        """
        self.__siteId = siteId
        self.__verbose = verbose
        self.__lfh = log
        #
        self.__setup_run_environment()

    def __setup_run_environment(self):
        """ Set up proper OneDep environment
        """
        self.__multiModeFlag = False
        if multiprocessing.cpu_count() > 4:
            self.__multiModeFlag = True
            self.__numProc = int(multiprocessing.cpu_count() / 2)
        #
        cI = ConfigInfo(self.__siteId)
        reqObj = InputRequest({}, verbose=self.__verbose, log=self.__lfh)
        reqObj.setValue("TopSessionPath", cI.get("SITE_WEB_APPS_TOP_SESSIONS_PATH"))
        reqObj.setValue("WWPDB_SITE_ID", self.__siteId)
        sObj = reqObj.newSessionObj()
        self.__tmpDirPath = sObj.getPath()
        self.__lfh.write("Temporary session directory: %s\n" % self.__tmpDirPath)
        #
        cICommon = ConfigInfoAppCommon(self.__siteId)
        cIAppCc = ConfigInfoAppCc(self.__siteId)
        #
        packagePath = cICommon.get_site_packages_path()
        pdb2glycanPath = os.path.join(os.path.abspath(packagePath), "pdb2glycan", "bin", "PDB2Glycan")
        #
        self.__environmental_setting = " RCSBROOT=" + cICommon.get_site_annot_tools_path() + "; export RCSBROOT; " \
            + " COMP_PATH=" + cIAppCc.get_site_cc_cvs_path() + "; export COMP_PATH; " \
            + " PDB2GLYCAN=" + pdb2glycanPath + "; export PDB2GLYCAN; " \
            + " PRD_PATH=" + cIAppCc.get_site_prd_cvs_path() + "; export PRD_PATH; "
        #
# CCD definitions are needed for testing since the production CCD archive do not have the updated CCDs yet.
        self.__topDirPath = os.getenv("TOP_DIRPATH")
        additionalCompPath = " -additional_comp_path " + os.path.join(self.__topDirPath, "ccd_definition") + " "
        #
        self.__remediationProgram = "$RCSBROOT/bin/MetalCoordinationRemediation" + additionalCompPath
        self.__mergeProgram = "$RCSBROOT/bin/MergeMetalCoordinationAnnotation" + additionalCompPath
        #

    def run(self, inputIdListFile):
        """ Run metalloprotein remediation process
        """
        startTime = time.time()
        start = time.strftime("%Y %m %d %H:%M:%S", time.localtime())
        #
        idList = self.__readFileAsLineList(inputIdListFile)
        if len(idList) == 0:
            return
        #
        idFilePairList = self.__getLatestModelFileFromDataArchive(idList)
        if len(idFilePairList) == 0:
            return
        #
        diagMap = {}
        finishedList = []
        #
        if self.__multiModeFlag:
            ok, failList, retLists, diagList = self.__runMultiProcess(idFilePairList, "_runMultiRemediationProcess")
            #
            if len(diagList) > 0:
                for diagTupl in diagList:
                    diagMap[diagTupl[0]] = diagTupl[1]
                #
            #
            if (len(retLists) > 0) and (len(retLists[0]) > 0):
                finishedList = retLists[0]
            #
        else:
            retLists, diagList = self._runSingleRemediationProcess(idFilePairList)
            #
            if len(diagList) > 0:
                for diagTupl in diagList:
                    diagMap[diagTupl[0]] = diagTupl[1]
                #
            #
            if (len(retLists) > 0) and (len(retLists[0]) > 0):
                finishedList = retLists[0]
            #
        #
        self.__lfh.write("\nSummary:\n")
        #
        for entryTupl in idFilePairList:
            if entryTupl[0] in finishedList:
                self.__lfh.write("%s: Finished.\n" % entryTupl[0])
            else:
                self.__lfh.write("%s:\n" % entryTupl[0])
            #
            if entryTupl[0] not in diagMap:
                continue
            #
            self.__lfh.write("\t%s\n" % ("\n\t".join(diagMap[entryTupl[0]])))
        #
        endTime = time.time()
        end = time.strftime("%Y %m %d %H:%M:%S", time.localtime())
        self.__lfh.write("Start: %s\nEnd: %s\nCompleted in %.4f seconds.\n" % (start, end, endTime - startTime))

    def __readFileAsLineList(self, inputFilePath):
        """ Read input file and return a list with each line in file as item.
        """
        returnList = []
        if os.access(inputFilePath, os.F_OK):
            fin = open(inputFilePath, "r")
            data = fin.read()
            fin.close()
            #
            for line in data.split("\n"):
                line = line.strip()
                if not line:
                    continue
                #
                returnList.append(line)
            #
        #
        return returnList 

    def __getLatestModelFileFromDataArchive(self, idList):
        """ Find latest version of model coordinates file from data archive directory
        """
        pI = PathInfo(siteId=self.__siteId, sessionPath=self.__tmpDirPath, verbose=self.__verbose, log=self.__lfh)
        #
        idFilePairList = []
        for depId in idList:
            pdbxFilePath = pI.getFilePath(depId, contentType="model", formatType="pdbx", fileSource="archive", versionId="latest", partNumber="1")
            if not os.access(pdbxFilePath, os.F_OK):
                self.__lfh.write("Can't find the latest version of model coordinates file from data archive directory for entry '%s'.\n" % depId)
                continue
            #
            idFilePairList.append( ( depId, pdbxFilePath ) )
        #
        return idFilePairList

    def __runMultiProcess(self, idList, method, numResults=1):
        """ Run multiple processing with MultiProcUtil class
        """
        chunk_size = int(len(idList) / self.__numProc)
        if chunk_size < 1:
            chunk_size = 1
        #
        if chunk_size > 10:
            chunk_size = 10
        #
        mpu = MultiProcUtil(verbose=self.__verbose)
        mpu.set(workerObj=self, workerMethod=method)
        mpu.setWorkingDir(self.__tmpDirPath)
        return mpu.runMulti(dataList=idList, numProc=self.__numProc, numResults=numResults, chunkSize=chunk_size)

    def _runMultiRemediationProcess(self, dataList, procName, optionsD, workingDir):
        """ Multiple processing interface
        """
        rList = []
        resultList = []
        diagTextList = []
        for entryTupl in dataList:
            errList = []
            try:
                entryDirPath = os.path.join(self.__tmpDirPath, entryTupl[0])
                self.__removeDirectory(entryDirPath)
                self.__makeDirectory(entryDirPath)
                ok = True
                for task in ( "_runRemediationProgram", "_runFindGeoMetalCoordProgram", "_runMergeProgram" ):
                    ok,msgList = getattr(self, task)(entryTupl, entryDirPath)
                    if len(msgList) > 0:
                        errList.extend(msgList)
                    #
                    if not ok:
                        break
                    #
                #
                if not ok:
                    continue
                #
                resultList.append(entryTupl[0])
                rList.append(entryTupl)
                #
# comment out for testing
#               self.__removeDirectory(entryDirPath)
            except Exception as e:
                errList.append(str(e))
            #
            if len(errList) > 0:
                diagTextList.append( ( entryTupl[0], errList ) )
            #
        #
        return rList, resultList, diagTextList

    def _runSingleRemediationProcess(self, dataList):
        """ Sequential processing
        """
        resultList = []
        diagTextList = []
        for entryTupl in dataList:
            errList = []
            try:
                entryDirPath = os.path.join(self.__tmpDirPath, entryTupl[0])
                self.__removeDirectory(entryDirPath)
                self.__makeDirectory(entryDirPath)
                ok = True
                for task in ( "_runRemediationProgram", "_runFindGeoMetalCoordProgram", "_runMergeProgram" ):
                    ok,msgList = getattr(self, task)(entryTupl, entryDirPath)
                    if len(msgList) > 0:
                        errList.extend(msgList)
                    #
                    if not ok:
                        break
                    #
                #
                if not ok:
                    continue
                #
                resultList.append(entryTupl[0])
                #
# comment out for testing
#               self.__removeDirectory(entryDirPath)
            except Exception as e:
                errList.append(str(e))
            #
            if len(errList) > 0:
                diagTextList.append( ( entryTupl[0], errList ) )
            #
        #
        return [ resultList ], diagTextList

    def __makeDirectory(self, dirPath):
        """ Make a directory if it does not exist.
        """
        if not os.access(dirPath, os.F_OK):
            os.makedirs(dirPath)
        #

    def __removeDirectory(self, dirPath):
        """ Remove a directory if it exists.
        """
        if os.access(dirPath, os.F_OK):
            shutil.rmtree(dirPath)
        #

    def _runRemediationProgram(self, entryTupl, entryDirPath):
        """ Run MetalCoordinationRemediation program 
        """
        inputFilePath = entryTupl[1]
        outputFilePath = os.path.join(entryDirPath, entryTupl[0] + ".cif")
        atomListFilePath = os.path.join(entryDirPath, entryTupl[0] + ".metal-containing-atom.txt")
        logFilePath = os.path.join(entryDirPath, "output.log")
        #
        cmd = "cd " + entryDirPath + " ; " + self.__environmental_setting + self.__remediationProgram + " -input " + inputFilePath \
            + " -output " + outputFilePath + " -metal_containing_residue " + atomListFilePath + " -log " + logFilePath \
            + "  > clog 2>&1 ; "
        #
        os.system(cmd)
        #
        ret = False
        msgList = []
        #
        if os.access(outputFilePath, os.F_OK):
            ret = True
        else:
            msgList.append("Updating model coordinate file failed.")
        #
        for filePath in ( logFilePath, os.path.join(entryDirPath, "clog") ):
            errList = self.__readLogFile("MetalCoordinationRemediation", filePath)
            if len(errList) > 0:
                msgList.extend(errList)
            #
        #
        return ret,msgList

    def _runFindGeoMetalCoordProgram(self, entryTupl, entryDirPath):
        """ Run FindGeo and MetalCoord programs via API
        """
        msgList = []
        inputFilePath = os.path.join(entryDirPath, entryTupl[0] + ".cif")
        if not os.access(inputFilePath, os.F_OK):
            msgList.append("Mising " + inputFilePath + " file.")
            return False,msgList
        #
        lineList = self.__readFileAsLineList(os.path.join(entryDirPath, entryTupl[0] + ".metal-containing-atom.txt"))
        if len(lineList) == 0:
            return True,msgList
        #
        ccIdList = []
        for line in lineList:
            atomTupl = line.split(" ")
            #
            if atomTupl[1] not in ccIdList:
                ccIdList.append(atomTupl[1])
            #
        #
        msgList = []
        #
        # Run FindGeo/MetalCoord APIs
        #
        for programTuple in ( ( "FindGeo", "metal-findgeo" ), ( "MetalCoord", "metal-metalcoord-stats" ) ):
            if (programTuple[0] == "MetalCoord") and (len(ccIdList) == 0):
                continue
            #
            outputFilePath = os.path.join(entryDirPath, entryTupl[0] + "." + programTuple[0] + ".json")
            #
            dp = RcsbDpUtility(tmpPath=self.__tmpDirPath, siteId=self.__siteId, verbose=self.__verbose, log=self.__lfh)
            dp.imp(inputFilePath)
            if programTuple[0] == "MetalCoord":
                if len(ccIdList) > 1:
                    dp.addInput(name="ligands", value=ccIdList)
                else:
                    dp.addInput(name="ligands", value=ccIdList[0])
                #
            #
            dp.op(programTuple[1])
            dp.exp(outputFilePath)
            dp.cleanup()
            #
            if not os.access(outputFilePath, os.F_OK):
                msgList.append("Run " + programTuple[0] + " failed: missing json output file.")
            #
        #
        return True,msgList

    def _runMergeProgram(self, entryTupl, entryDirPath):
        """
        """
        msgList = []
        inputFilePath = os.path.join(entryDirPath, entryTupl[0] + ".cif")
        if not os.access(inputFilePath, os.F_OK):
            msgList.append("Mising " + inputFilePath + " file.")
            return False,msgList
        #
        outputFilePath = os.path.join(entryDirPath, entryTupl[0] + "_updated.cif")
        annotationFilePath = os.path.join(entryDirPath, entryTupl[0] + ".annotation.txt")
        for filePath in ( outputFilePath, annotationFilePath ):
            if os.access(filePath, os.F_OK):
                os.remove(filePath)
            #
        #
        lineList = self.__readFileAsLineList(os.path.join(entryDirPath, entryTupl[0] + ".metal-containing-atom.txt"))
        #
        if len(lineList) > 0:
            errList = self.__readJsonOutputFiles(entryTupl, entryDirPath, lineList, annotationFilePath)
            if len(errList) > 0:
                msgList.extend(errList)
            #
        #
        logFilePath = os.path.join(entryDirPath, "output1.log")
        #
        cmd = "cd " + entryDirPath + " ; " + self.__environmental_setting + self.__mergeProgram + " -input " + inputFilePath + " -output " + outputFilePath
        if os.access(annotationFilePath, os.F_OK):
            cmd += " -metal_coordination " + annotationFilePath
        #
        cmd += " -log " + logFilePath + "  > clog1 2>&1 ; "
        #
        os.system(cmd)
        #
        ret = False
        if os.access(outputFilePath, os.F_OK):
            ret = True
# comment out for testing
#           pI = PathInfo(siteId=self.__siteId, sessionPath=self.__tmpDirPath, verbose=self.__verbose, log=self.__lfh)
#           pdbxFilePath = pI.getFilePath(entryTupl[0], contentType="model", formatType="pdbx", fileSource="archive", versionId="next", partNumber="1")
#           shutil.copyfile(outputFilePath, pdbxFilePath)
#           if os.access(pdbxFilePath, os.F_OK):
#               if filecmp.cmp(outputFilePath, pdbxFilePath):
#                   ret = True
#               #
#           #
        else:
            msgList.append("Merging metal coordination annotation information failed.")
        #
        for filePath in ( logFilePath, os.path.join(entryDirPath, "clog1") ):
            errList = self.__readLogFile("MergeMetalCoordinationAnnotation", filePath)
            if len(errList) > 0:
                msgList.extend(errList)
            #
        #
        return ret,msgList

    def __readLogFile(self, program, logFilePath):
        """ Read log error message from log file. For repeated error message, only first message is recorded.
        """
        if not os.access(logFilePath, os.F_OK):
            return ""
        #
        statinfo = os.stat(logFilePath)
        if statinfo.st_size == 0:
            return ""
        #
        f = open(logFilePath, "r")
        data = f.read()
        f.close()
        #
        errList = []
        repeatD = {}
        dlist = data.split("\n")
        for line in dlist:
            if not line:
                continue
            #
            if line in repeatD:
                continue
            #
            repeatD[line] = "y"
            #
            if (line == "Finished!") or (line == "Reading 12739 atom_site records <--> Writing 12835 atom_site records."):
                continue
            #
            if line == "Segmentation fault":
                if program:
                    errList.append(program + ": " + line)
                else:
                    errList.append(line)
                #
            else:
                errList.append(line)
            #
        #
        return errList

    def __readJsonOutputFiles(self, entryTupl, entryDirPath, lineList, annotationFilePath):
        """
        """
        atomList = []
        for line in lineList:
            atomList.append(line.split(" "))
        #
        coordinationItem = ( "chain", "residue", "sequence", "icode", "metal", "altloc", "metalElement", "coordination", "class", "tag", \
                             "class_generic", "class_abbr", "provenance", "coordination_number_allowed", "descriptor", "sphere" )
        #
        sphereItem = ( "chain", "residue", "sequence", "icode", "name", "altloc", "element", "operator", "atom_place" )
        #
        errList = []
        resultListMap = {}
        #
        try:
            for program in ( "FindGeo", "MetalCoord" ):
                josnFilePath = os.path.join(entryDirPath, entryTupl[0] + "." + program + ".json")
                if not os.access(josnFilePath, os.F_OK):
                    continue
                #
                with open(josnFilePath) as DATA:
                    jsonObj = json.load(DATA)
                    if len(jsonObj) == 0:
                        errList.append("Run " + program + ": empty json output file.")
                    #
                    if "error" in jsonObj:
                        errList.append("Run " + program + " failed: " + jsonObj["error"])
                    #
                    for coordObj in jsonObj:
                        dataList = []
                        tag_val = ""
                        for item in coordinationItem:
                            val = ""
                            if item == "sphere":
                                val = []
                                if item in coordObj:
                                    for sphereObj in coordObj[item]:
                                        sphereList = []
                                        for item1 in sphereItem:
                                            val1 = ""
                                            if item1 in sphereObj:
                                                val1 = str(sphereObj[item1])
                                                if (val1 == "?") or (val1 == "."):
                                                    val1 = ""
                                                #
                                                if (len(val1) < 2) and (item1 == "symmetry"):
                                                    val1 = ""
                                                #
                                            #
                                            if item1 == "atom_place":
                                                val1 = str(len(val) + 1)
                                            #
                                            sphereList.append(val1)
                                        #
                                        val.append(sphereList)
                                    #
                                #
                                dataList.append(val)
                            elif item == "provenance":
                                dataList.append(program)
                            else:
                                val = ""
                                if item in coordObj:
                                    val = str(coordObj[item])
                                    if (val == "?") or (val == "."):
                                        val = ""
                                    #
                                    if val != "":
                                        if item == "tag":
                                            val = val.lower()
                                            tag_val = val
                                        elif item == "coordination_number_allowed":
                                            if (tag_val == "regular") and (val.upper() == "YES"):
                                                val = "Expected"
                                            #elif val.upper() == "NO":
                                            else:
                                                val = "Unexpected"
                                            #
                                        #
                                    #
                                #
                                dataList.append(val)
                            #
                        #
                        if (dataList[8] == "") and (dataList[10] == "") and (dataList[11] == ""):
                            continue
                        #
                        key = "|".join(dataList[:6])
                        if key in resultListMap:
                            resultListMap[key].append(dataList)
                        else:
                            resultListMap[key] = [ dataList ]
                        #
                    #
                #
            #
        except Exception as e:
            errList.append(str(e))
        #
        if len(resultListMap) == 0:
            errList.append("Missing metal coordination annotation from FindGeo/MetalCoord programs.")
            return errList
        #
        coord = 0
        fth = open(annotationFilePath, "w")
        for atomTupl in atomList:
            if atomTupl[3] == "?":
                atomTupl[3] = ""
            #
            if atomTupl[5] == "?":
                atomTupl[5] = ""
            #
            key = "|".join(atomTupl)
            if key in resultListMap:
                for resultList in resultListMap[key]:
                    coord += 1
                    fth.write("coord_%d|%s\n" % (coord, "|".join(resultList[:-1])))
                    if len(resultList[-1]) > 0:
                        sphere = 0
                        for sphereList in resultList[-1]:
                            sphere += 1
                            fth.write("sphere_%d_%d|%s\n" % (coord, sphere, "|".join(sphereList)))
                        #
                    #
                #
            #
        #
        fth.close()
        #
        return errList

if __name__ == "__main__":
    obj = MetalCoordinationProcess(siteId=os.getenv("WWPDB_SITE_ID"), verbose=False)
    obj.run(sys.argv[1])
