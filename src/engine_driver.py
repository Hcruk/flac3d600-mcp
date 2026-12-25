# Executed by the FLAC3D 6.0 embedded Python 2.7 interpreter.
import json
import os

import itasca


def run_request(request_file):
    with open(request_file) as source:
        request = json.load(source)

    result = {'success': False}
    try:
        itasca.command((u"program call '%s'" % request['dat']).encode('mbcs'))
        for history in request['histories']:
            command = u"history export '%s' file '%s'" % (history['name'], history['path'])
            itasca.command(command.encode('mbcs'))
        result['success'] = True
    except Exception as error:
        result['error'] = repr(error)

    destination = os.path.join(os.path.dirname(request_file), 'outcome.json')
    with open(destination + '.tmp', 'w') as output:
        json.dump(result, output)
    os.rename(destination + '.tmp', destination)
    return result['success']
