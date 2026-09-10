"""
Phone Object allows websites and custom applications to verify phone numbers down
to 7 and 10 digits, update area codes, and append data about the phone number.

High-level flow of this sample:
  1. SETUP     - create an mdPhone instance, hand it the license string and the path to
                 the data files, then Initialize() (one time).
  2. INPUT     - feed a phone number in.
  3. PROCESS   - Lookup() validates the number and appends its data.
  4. READ      - pull the results back out with the Get* getters
                 (GetAreaCode, GetCity, GetState, GetTimeZone, ...).
  5. INTERPRET - GetResults() returns comma-separated result codes describing what the
                 object did/found; each code has a human description.

The pieces in this file map onto that flow:
  - run_as_console / parse_arguments : console harness (argument parsing + the interactive loop).
  - PhoneObject                      : thin wrapper around mdPhone that owns setup + the call sequence.
  - DataContainer                    : plain holder for one record's input and output.

Where mdPhone comes from:
  The mdPhone class lives in mdPhone_pythoncode.py, a generated Python wrapper over
  libmdPhone.so that the accompanying MelissaPhoneObjectLinuxPython3.sh script
  downloads on every run.

Reference:
  Quickstart    : https://docs.melissa.com/on-premise-api/phone-object/phone-object-quickstart.html
  Release notes : https://releasenotes.melissa.com/on-premise-api/phone-object/
  Result codes  : https://docs.melissa.com/on-premise-api/phone-object/result-codes.html
"""

import mdPhone_pythoncode
import os
import sys
import json


class DataContainer:
    """Data holder for a single record: carries the input phone number in and the result codes out."""
    def __init__(self, phone="", zip_code="", result_codes=[]):

        # Input: the phone number to process.
        self.phone = phone

        # Input: optional ZIP code passed to Lookup to help disambiguate the number.
        # This sample never populates it, so Lookup receives an empty string.
        self.zip_code = zip_code

        # Output: comma-separated result codes from GetResults().
        self.result_codes = result_codes

class PhoneObject:
    """
    Wrapper that owns a single Melissa Phone Object instance and encapsulates the two
    things every Melissa object needs: one-time setup (license + data files) and the
    per-record processing sequence. Reuse one instance across many numbers; do NOT
    re-initialize per number.
    """
    def __init__(self, license, data_path):
        """
        Perform the mandatory one-time setup, in this required order:
          1. SetLicenseString - authorize the object.
          2. Initialize       - point the object at the data files and load them.

        Args:
            license: The Melissa license string used to authorize the object.
            data_path: Path to the folder containing the Phone Object data files.
        """
        # Set license string and set path to data files
        # The underlying Melissa Phone Object instance.
        self.md_phone_obj = mdPhone_pythoncode.mdPhone()
        self.md_phone_obj.SetLicenseString(license)
        # Path to the Phone Object data files.
        self.data_path = data_path

        # Point the object at the data files and load them. The returned ProgramStatus
        # reports whether initialization succeeded.
        # If you see a different date than expected, check your license string and either download the new data files
        # or use the Melissa Updater program to update your data files.
        p_status = self.md_phone_obj.Initialize(data_path)

        # If an issue occurred, please investigate the common causes.
        # Common causes: an invalid/expired license, or missing/wrong-path data files.
        if (p_status != mdPhone_pythoncode.ProgramStatus.ErrorNone):
            print("Failed to Initialize Object.")
            print(p_status)
            return

        # Diagnostic information, handy for confirming the object loaded the data you expect:

        # Build date of the data files
        print(f"                DataBase Date: {self.md_phone_obj.GetDatabaseDate()}")

        # When the license stops working
        print(f"              Expiration Date: {self.md_phone_obj.GetLicenseExpirationDate()}")

        # This number should match with the file properties of the Melissa Object binary file.
        # If TEST appears with the build number, there may be a license key issue.
        print(f"               Object Version: {self.md_phone_obj.GetBuildNumber()}\n")


    def execute_object_and_result_codes(self, data):
        """
        Run the full Phone Object processing sequence for one phone number and capture its
        result codes. This is the canonical per-record call pattern to copy into your own
        application:
          Lookup -> GetResults

        Args:
            data: The record to process; its phone number is read as input.

        Returns:
            A DataContainer carrying the same input plus this run's result codes.
        """

        # Validate the number and append its data
        self.md_phone_obj.Lookup(data.phone, data.zip_code)

        # Other Phone Object operations, available if you need them:
        # self.md_phone_obj.CorrectAreaCode(data.phone, data.zip_code)
        # self.md_phone_obj.ComputeDistance(0.0, 0.0, 0.0, 0.0)
        # self.md_phone_obj.ComputeBearing(0.0, 0.0, 0.0, 0.0)

        # Collect the result codes for this run
        # ResultsCodes explain any issues Phone Object has with the object.
        # List of result codes for Phone Object
        # https://docs.melissa.com/on-premise-api/phone-object/result-codes.html
        result_codes = self.md_phone_obj.GetResults()

        return DataContainer(data.phone, data.zip_code, result_codes)


def parse_arguments():
    """
    Read the supported command-line options and return them as a (license, test_phone,
    data_path) tuple.

    Recognized flags (each followed by its value, e.g. "--phone 8002356766"):
      --license / -l   : the Melissa license string
      --phone / -p     : a phone number to test in one-shot mode
      --dataPath / -d  : path to the Phone Object data files

    Returns:
        A (license, test_phone, data_path) tuple, each entry empty when its flag
        was not supplied.
    """
    license, test_phone, data_path = "", "", ""

    args = sys.argv
    index = 0
    for arg in args:

        if (arg == "--license") or (arg == "-l"):
            if (args[index+1] != None):
                license = args[index+1]
        if (arg == "--phone") or (arg == "-p"):
            if (args[index+1] != None):
                test_phone = args[index+1]
        if (arg == "--dataPath") or (arg == "-d"):
            if (args[index+1] != None):
                data_path = args[index+1]
        index += 1

    return (license, test_phone, data_path)

def run_as_console(license, test_phone, data_path):
    """
    Set up the Phone Object once, then drive the input -> process -> output cycle.

    In interactive mode (no --phone) it loops, asking for a new phone number each pass
    until the user answers "N". In one-shot mode (--phone supplied) it runs a single pass
    and exits.

    Args:
        license: The Melissa license string used to initialize the object.
        test_phone: A phone number to process in one-shot mode; if empty, the program
            prompts interactively.
        data_path: Path to the Phone Object data files.
    """
    print("\n\n========== WELCOME TO MELISSA PHONE OBJECT LINUX PYTHON3 ===========\n")

    # Construct the wrapper. This is where the object is licensed, pointed at the data
    # files, and initialized (see the PhoneObject constructor above).
    phone_object = PhoneObject(license, data_path)

    should_continue_running = True

    # Gate the program on a successful initialization. If the data files could not be
    # loaded (bad/expired license, missing or wrong-path data files, ...),
    # GetInitializeErrorString() returns the reason instead of "No error" and we skip
    # the processing loop entirely.
    if phone_object.md_phone_obj.GetInitializeErrorString() != "No error":
      should_continue_running = False

    while should_continue_running:
        if test_phone == None or test_phone == "":
          # Interactive mode: prompt the user for a phone number.
          print("\nFill in each value to see the Phone Object results")
          phone = str(input("Phone: "))
        else:
          # One-shot mode: use the phone number passed on the command line.
          phone = test_phone

        # Holder for this pass's input and result codes.
        data = DataContainer(phone)

        # Print user input
        print("\n============================== INPUTS ==============================\n")
        print(f"\t               Phone: {phone}")

        # Execute Phone Object
        # Runs the Lookup and returns the result codes.
        data_container = phone_object.execute_object_and_result_codes(data)

        # Print output
        # Each Get* getter below returns one component the object produced for the most
        # recently processed phone number. These read directly from the mdPhone instance,
        # which still holds the results from the Execute call above.
        print("\n============================== OUTPUT ==============================\n")
        print("\n\tPhone Object Information:")

        print(f"\t     Area Code: {phone_object.md_phone_obj.GetAreaCode()}")
        print(f"\t        Prefix: {phone_object.md_phone_obj.GetPrefix()}")
        print(f"\t        Suffix: {phone_object.md_phone_obj.GetSuffix()}")
        print(f"\t          City: {phone_object.md_phone_obj.GetCity()}")
        print(f"\t         State: {phone_object.md_phone_obj.GetState()}")
        print(f"\t      Latitude: {phone_object.md_phone_obj.GetLatitude()}")
        print(f"\t     Longitude: {phone_object.md_phone_obj.GetLongitude()}")
        print(f"\t     Time Zone: {phone_object.md_phone_obj.GetTimeZone()}")
        print(f"\t  Result Codes: {data_container.result_codes}")

        # Other data the Phone Object can return - uncomment any you need:
        # print(f"\t New Area Code: {phone_object.md_phone_obj.GetNewAreaCode()}")
        # print(f"\t     Extension: {phone_object.md_phone_obj.GetExtension()}")
        # print(f"\t    CountyFips: {phone_object.md_phone_obj.GetCountyFips()}")
        # print(f"\t    CountyName: {phone_object.md_phone_obj.GetCountyName()}")
        # print(f"\t           Msa: {phone_object.md_phone_obj.GetMsa()}")
        # print(f"\t          Pmsa: {phone_object.md_phone_obj.GetPmsa()}")
        # print(f"\tTime Zone Code: {phone_object.md_phone_obj.GetTimeZoneCode()}")
        # print(f"\t  Country Code: {phone_object.md_phone_obj.GetCountryCode()}")
        # print(f"\t      Distance: {phone_object.md_phone_obj.GetDistance()}")


        # Result codes come back as a single comma-separated string (e.g. "PS01,PS08").
        # Split it and ask the object for a readable description of each code.
        # ResultCodeDescriptionLong requests the long-form text; a short form is also
        # available via ResultCodeDescriptionShort
        rs = data_container.result_codes.split(',')
        for r in rs:
            print(f"        {r}: {phone_object.md_phone_obj.GetResultCodeDescription(r, mdPhone_pythoncode.ResultCdDescOpt.ResultCodeDescriptionLong)}")


        is_valid = False

        # In one-shot mode there is nothing more to do after a single pass: mark the
        # input handled and stop the outer loop.
        if not (test_phone == None or test_phone == ""):
            is_valid = True
            should_continue_running = False
        # Interactive mode: ask whether to process another phone number. Keep prompting
        # until we get a valid Y/N. "N" ends the program; "Y" falls through to another pass.
        while not is_valid:

            test_another_response = input(str("\nTest another phone? (Y/N)\n"))


            if not (test_another_response == None or test_another_response == ""):
                test_another_response = test_another_response.lower()
            if test_another_response == "y":
                is_valid = True

            elif test_another_response == "n":
                is_valid = True
                should_continue_running = False
            else:

              print("Invalid Response, please respond 'Y' or 'N'")

    print("\n============= THANK YOU FOR USING MELISSA PYTHON3 OBJECT ===========\n")



# ---------------------------- MAIN STARTS HERE ----------------------------

# Read the optional command-line arguments, then hand control to run_as_console, which
# performs the actual Phone Object setup and processing.
license, test_phone, data_path = parse_arguments()

run_as_console(license, test_phone, data_path)