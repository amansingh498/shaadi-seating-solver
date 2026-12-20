FROM public.ecr.aws/lambda/python:3.12

COPY functions/solve/requirements.txt ${LAMBDA_TASK_ROOT}/
RUN pip install --no-cache-dir -r ${LAMBDA_TASK_ROOT}/requirements.txt

COPY solver ${LAMBDA_TASK_ROOT}/solver
COPY functions/__init__.py ${LAMBDA_TASK_ROOT}/functions/__init__.py
COPY functions/shared.py ${LAMBDA_TASK_ROOT}/functions/shared.py
COPY functions/solve ${LAMBDA_TASK_ROOT}/functions/solve

CMD [ "functions.solve.handler.lambda_handler" ]
